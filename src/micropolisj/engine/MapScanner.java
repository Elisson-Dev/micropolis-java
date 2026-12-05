// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

import java.util.*;

import static micropolisj.engine.TileConstants.*;
import static micropolisj.engine.TrafficGen.ZoneType;

/**
 * Estratégia concreta de {@link TileBehavior} que processa zonas urbanas e grandes
 * edificações a cada ciclo de simulação do mapa.
 *
 * <p>Durante a varredura periódica executada pelo motor {@link Micropolis}, cada
 * estrutura multi-tile (zonas R/C/I, usinas, bombeiros, polícia, estádios, aeroportos,
 * portos, hospitais e igrejas) é ativada a partir do seu <em>tile central</em> (chave).
 * Esta classe implementa o padrão <b>Strategy</b> parametrizado pelo enum {@link B},
 * concentrando:
 * <ul>
 *   <li>verificação e propagação de energia elétrica nas zonas ({@link #checkZonePower()},
 *       {@link #setZonePower()});</li>
 *   <li>geração de energia em usinas a carvão e nucleares, incluindo risco de colapso
 *       nuclear ({@link #doCoalPower()}, {@link #doNuclearPower()});</li>
 *   <li>cobertura de bombeiros e polícia, atividade em estádios e geração de aviões,
 *       helicópteros e navios em aeroportos e portos;</li>
 *   <li>surgimento automático, reparo e remoção de hospitais e igrejas
 *       ({@link #makeHospital()}, {@link #doHospitalChurch()});</li>
 *   <li>regeneração periódica de danos parciais em edifícios ({@link #repairZone(char, int)});</li>
 *   <li>crescimento e decaimento estocástico de zonas residenciais, comerciais e
 *       industriais em função de demanda (<em>valves</em>), tráfego, valor do terreno,
 *       poluição e energia elétrica.</li>
 * </ul>
 *
 * @see TileBehavior
 * @see TerrainBehavior
 * @see TrafficGen
 */
class MapScanner extends TileBehavior
{
	/** Estratégia específica de zona ou edificação associada a esta instância. */
	final B behavior;
	/** Simulador de tráfego reutilizado pelas zonas e serviços públicos para checar vias e rotas. */
	TrafficGen traffic;

	/**
	 * Constrói um processador de zona vinculado à cidade e à variante de comportamento {@code behavior}.
	 *
	 * @param city instância do motor da cidade em simulação.
	 * @param behavior tipo de zona ou edificação tratado por esta estratégia.
	 */
	MapScanner(Micropolis city, B behavior)
	{
		super(city);
		this.behavior = behavior;
		this.traffic = new TrafficGen(city);
	}

	/**
	 * Enumeração das estratégias de simulação de zonas urbanas e grandes
	 * estruturas cívicas/infraestruturais tratadas por {@link MapScanner}.
	 */
	public static enum B
	{
		/** Zona residencial (lote livre {@code RESCLR} com casas soltas ou prédios residenciais). */
		RESIDENTIAL,
		/** Hospital ou igreja construídos automaticamente sobre áreas residenciais. */
		HOSPITAL_CHURCH,
		/** Zona comercial (de lote vazio {@code COMCLR} até arranha-céus comerciais). */
		COMMERCIAL,
		/** Zona industrial (de lote vazio {@code INDCLR} até grandes complexos fabris). */
		INDUSTRIAL,
		/** Usina termelétrica a carvão (4x4). */
		COAL,
		/** Usina nuclear (4x4), sujeita a risco de derretimento (<em>meltdown</em>). */
		NUCLEAR,
		/** Corpo de bombeiros (3x3), contribui para o mapa de cobertura contra incêndios. */
		FIRESTATION,
		/** Delegacia de polícia (3x3), contribui para o mapa de cobertura contra criminalidade. */
		POLICESTATION,
		/** Estádio vazio (4x4), pode iniciar partidas periodicamente quando energizado. */
		STADIUM_EMPTY,
		/** Estádio cheio com partida em andamento (4x4), retorna ao estado vazio após alguns ciclos. */
		STADIUM_FULL,
		/** Aeroporto (6x6), gera aviões e helicópteros quando energizado. */
		AIRPORT,
		/** Porto marítimo (4x4), gera navios quando energizado e não há outro navio ativo. */
		SEAPORT;
	}

	/**
	 * Despacha a ativação do tile central atual para o método correspondente à
	 * estratégia {@link #behavior}.
	 */
	@Override
	public void apply()
	{
		switch (behavior) {
		case RESIDENTIAL:
			doResidential();
			return;
		case HOSPITAL_CHURCH:
			doHospitalChurch();
			return;
		case COMMERCIAL:
			doCommercial();
			return;
		case INDUSTRIAL:
			doIndustrial();
			return;
		case COAL:
			doCoalPower();
			return;
		case NUCLEAR:
			doNuclearPower();
			return;
		case FIRESTATION:
			doFireStation();
			return;
		case POLICESTATION:
			doPoliceStation();
			return;
		case STADIUM_EMPTY:
			doStadiumEmpty();
			return;
		case STADIUM_FULL:
			doStadiumFull();
			return;
		case AIRPORT:
			doAirport();
			return;
		case SEAPORT:
			doSeaport();
			return;
		default:
			assert false;
		}
	}

	/**
	 * Atualiza o estado de energia elétrica da zona atual e contabiliza a zona nos
	 * totais globais da cidade ({@code poweredZoneCount} ou {@code unpoweredZoneCount}).
	 *
	 * @return {@code true} se a zona está energizada neste ciclo; {@code false} caso contrário.
	 */
	boolean checkZonePower()
	{
		boolean zonePwrFlag = setZonePower();

		if (zonePwrFlag)
		{
			city.poweredZoneCount++;
		}
		else
		{
			city.unpoweredZoneCount++;
		}

		return zonePwrFlag;
	}

	/**
	 * Sincroniza o estado elétrico armazenado no tile central da zona com a malha
	 * elétrica atual da cidade ({@code city.hasPower(xpos, ypos)}).
	 *
	 * <p>Usinas ({@code NUCLEAR} e {@code POWERPLANT}) são sempre consideradas energizadas
	 * por serem fontes geradoras. Sempre que ocorre transição de desligada para ligada
	 * (ou vice-versa), atualiza a flag de energia do tile e notifica o motor via
	 * {@code powerZone} ou {@code shutdownZone} para atualizar a área completa da zona.
	 *
	 * @return {@code true} se a zona possui energia; {@code false} caso contrário.
	 */
	boolean setZonePower()
	{
		boolean oldPower = city.isTilePowered(xpos, ypos);
		boolean newPower = (
			tile == NUCLEAR ||
			tile == POWERPLANT ||
			city.hasPower(xpos,ypos)
			);

		if (newPower && !oldPower)
		{
			city.setTilePower(xpos, ypos, true);
			city.powerZone(xpos, ypos, getZoneSizeFor(tile));
		}
		else if (!newPower && oldPower)
		{
			city.setTilePower(xpos, ypos, false);
			city.shutdownZone(xpos, ypos, getZoneSizeFor(tile));
		}

		return newPower;
	}

	/**
	 * Posiciona uma zona (normalmente 3x3) no mapa, centrada na posição atual
	 * {@code (xpos, ypos)}, a partir dos metadados {@link TileSpec.BuildingInfo} do tile chave.
	 *
	 * <p>Nenhuma alteração é realizada se qualquer célula do retângulo ultrapassar os
	 * limites do mapa ou estiver ocupada por um tile indestrutível (incêndio, inundação
	 * ou radiação). Após gravar os tiles membros, atualiza {@link #tile} e reaplica o
	 * estado de energia elétrica com {@link #setZonePower()}.
	 *
	 * @param base identificador do tile central ("chave") da zona a construir.
	 * @return {@code true} se e somente se a zona foi efetivamente posicionada no mapa.
	 */
	boolean zonePlop(int base)
	{
		assert isZoneCenter(base);

		TileSpec.BuildingInfo bi = Tiles.get(base).getBuildingInfo();
		assert bi != null;
		if (bi == null)
			return false;

		// Valida toda a pegada (width x height) antes de modificar qualquer célula do mapa
		for (int y = ypos-1; y < ypos-1+bi.height; y++)
		{
			for (int x = xpos-1; x < xpos-1+bi.width; x++)
			{
				if (!city.testBounds(x, y)) {
					return false;
				}
				if (isIndestructible2(city.getTile(x,y))) {
					// tile radioativo, em chamas ou inundado impede a construção
					return false;
				}
			}
		}

		assert bi.members.length == bi.width * bi.height;
		int i = 0;
		for (int y = ypos-1; y < ypos-1+bi.height; y++)
		{
			for (int x = xpos-1; x < xpos-1+bi.width; x++)
			{
				city.setTile(x, y, (char) bi.members[i]);
				i++;
			}
		}

		// atualiza o atributo tile local após sobrescrever o centro da zona
		this.tile = city.getTile(xpos, ypos);

		setZonePower();
		return true;
	}

	/**
	 * Simula uma usina termelétrica a carvão ({@link B#COAL}, 4x4).
	 *
	 * <p>Verifica energia, incrementa {@code city.coalCount}, repara eventuais danos
	 * estruturais a cada 8 ciclos ({@link #repairZone(char, int)}) e registra sua
	 * coordenada em {@code city.powerPlants} para alimentar o algoritmo de distribuição
	 * elétrica da cidade.
	 */
	void doCoalPower()
	{
		boolean powerOn = checkZonePower();
		city.coalCount++;
		if ((city.cityTime % 8) == 0) {
			repairZone(POWERPLANT, 4);
		}

		city.powerPlants.add(new CityLocation(xpos,ypos));
	}

	/**
	 * Simula uma usina nuclear ({@link B#NUCLEAR}, 4x4).
	 *
	 * <p>Se desastres estiverem habilitados ({@code !city.noDisasters}), realiza um
	 * sorteio probabilístico baseado na tabela {@code city.MltdwnTab[city.gameLevel]}
	 * (quanto maior a dificuldade, maior o risco); caso sorteado, dispara um derretimento
	 * nuclear ({@code city.doMeltdown}) e encerra. Caso contrário, contabiliza a usina,
	 * executa reparo periódico a cada 8 ciclos e a registra em {@code city.powerPlants}.
	 */
	void doNuclearPower()
	{
		boolean powerOn = checkZonePower();
		if (!city.noDisasters && PRNG.nextInt(city.MltdwnTab[city.gameLevel]+1) == 0) {
			city.doMeltdown(xpos, ypos);
			return;
		}

		city.nuclearCount++;
		if ((city.cityTime % 8) == 0) {
			repairZone(NUCLEAR, 4);
		}

		city.powerPlants.add(new CityLocation(xpos, ypos));
	}

	/**
	 * Simula um corpo de bombeiros ({@link B#FIRESTATION}, 3x3).
	 *
	 * <p>Além de contar a estação e repará-la a cada 8 ciclos, calcula sua efetividade
	 * local {@code z} partindo de {@code city.fireEffect} (derivado do orçamento):
	 * a efetividade cai pela metade se a estação estiver sem energia elétrica e cai
	 * novamente pela metade se não houver estrada no perímetro ({@link TrafficGen#findPerimeterRoad()}).
	 * O valor final é somado ao mapa de cobertura {@code city.fireStMap} (escala 1:8).
	 */
	void doFireStation()
	{
		boolean powerOn = checkZonePower();
		city.fireStationCount++;
		if ((city.cityTime % 8) == 0) {
			repairZone(FIRESTATION, 3);
		}

		int z;
		if (powerOn) {
			z = city.fireEffect;  // se energizada, usa efetividade integral do orçamento
		} else {
			z = city.fireEffect/2; // sem energia, opera com metade da efetividade
		}

		traffic.mapX = xpos;
		traffic.mapY = ypos;
		if (!traffic.findPerimeterRoad()) {
			z /= 2;
		}

		city.fireStMap[ypos/8][xpos/8] += z;
	}

	/**
	 * Simula uma delegacia de polícia ({@link B#POLICESTATION}, 3x3).
	 *
	 * <p>Segue a mesma lógica de efetividade do corpo de bombeiros: parte de
	 * {@code city.policeEffect}, reduz pela metade sem energia elétrica e novamente
	 * pela metade sem estrada no perímetro, acumulando o resultado no mapa de
	 * policiamento {@code city.policeMap} (escala 1:8).
	 */
	void doPoliceStation()
	{
		boolean powerOn = checkZonePower();
		city.policeCount++;
		if ((city.cityTime % 8) == 0) {
			repairZone(POLICESTATION, 3);
		}

		int z;
		if (powerOn) {
			z = city.policeEffect;
		} else {
			z = city.policeEffect / 2;
		}

		traffic.mapX = xpos;
		traffic.mapY = ypos;
		if (!traffic.findPerimeterRoad()) {
			z /= 2;
		}

		city.policeMap[ypos/8][xpos/8] += z;
	}

	/**
	 * Simula um estádio vazio ({@link B#STADIUM_EMPTY}, 4x4).
	 *
	 * <p>Repara a estrutura a cada 16 ciclos e, se energizado, inicia periodicamente
	 * uma partida de futebol a cada 32 ciclos (defasado por {@code xpos + ypos} para
	 * dessincronizar múltiplos estádios), trocando para {@code FULLSTADIUM} e ativando
	 * os tiles animados {@code FOOTBALLGAME1} e {@code FOOTBALLGAME2}.
	 */
	void doStadiumEmpty()
	{
		boolean powerOn = checkZonePower();
		city.stadiumCount++;
		if ((city.cityTime % 16) == 0) {
			repairZone(STADIUM, 4);
		}

		if (powerOn)
		{
			if (((city.cityTime + xpos + ypos) % 32) == 0) {
				drawStadium(FULLSTADIUM);
				city.setTile(xpos+1,ypos, (char)(FOOTBALLGAME1));
				city.setTile(xpos+1,ypos+1,(char)(FOOTBALLGAME2));
			}
		}
	}

	/**
	 * Simula um estádio cheio ({@link B#STADIUM_FULL}, 4x4), encerrando a partida
	 * e restaurando os tiles do estádio vazio ({@code STADIUM}) a cada 8 ciclos.
	 */
	void doStadiumFull()
	{
		boolean powerOn = checkZonePower();
		city.stadiumCount++;
		if (((city.cityTime + xpos + ypos) % 8) == 0) {
			drawStadium(STADIUM);
		}
	}

	/**
	 * Simula um aeroporto ({@link B#AIRPORT}, 6x6).
	 *
	 * <p>Repara eventuais danos a cada 8 ciclos e, quando energizado, tenta lançar
	 * estocasticamente um avião (chance 1/6) e um helicóptero (chance 1/13) a partir
	 * de suas coordenadas.
	 */
	void doAirport()
	{
		boolean powerOn = checkZonePower();
		city.airportCount++;
		if ((city.cityTime % 8) == 0) {
			repairZone(AIRPORT, 6);
		}

		if (powerOn) {

			if (PRNG.nextInt(6) == 0) {
				city.generatePlane(xpos, ypos);
			}

			if (PRNG.nextInt(13) == 0) {
				city.generateCopter(xpos, ypos);
			}
		}
	}

	/**
	 * Simula um porto marítimo ({@link B#SEAPORT}, 4x4).
	 *
	 * <p>Repara eventuais danos a cada 16 ciclos e, se energizado e ainda não houver
	 * um navio ({@link SpriteKind#SHI}) ativo na cidade, gera um novo navio.
	 */
	void doSeaport()
	{
		boolean powerOn = checkZonePower();
		city.seaportCount++;
		if ((city.cityTime % 16) == 0) {
			repairZone(PORT, 4);
		}

		if (powerOn && !city.hasSprite(SpriteKind.SHI)) {
			city.generateShip();
		}
	}

	/**
	 * Constrói automaticamente um hospital ou uma igreja sobre uma zona residencial
	 * vazia quando houver demanda pendente calculada pelo motor ({@code city.needHospital > 0}
	 * ou {@code city.needChurch > 0}).
	 */
	void makeHospital()
	{
		if (city.needHospital > 0)
		{
			zonePlop(HOSPITAL);
			city.needHospital = 0;
		}

//FIXME- deveria ser 'else if' para evitar que uma igreja sobrescreva imediatamente o hospital recém-criado
		if (city.needChurch > 0)
		{
			zonePlop(CHURCH);
			city.needChurch = 0;
		}
	}

	/**
	 * Simula o tile central de um hospital ou de uma igreja ({@link B#HOSPITAL_CHURCH}).
	 *
	 * <p>Atualiza a energia e os contadores ({@code hospitalCount} / {@code churchCount}),
	 * executa reparo estrutural a cada 16 ciclos e, se a cidade estiver com excesso
	 * dessas edificações ({@code needHospital == -1} ou {@code needChurch == -1}),
	 * converte gradualmente o lote de volta em zona residencial limpa ({@code RESCLR})
	 * com probabilidade de {@code 1/21} por ativação.
	 */
	void doHospitalChurch()
	{
		boolean powerOn = checkZonePower();
		if (tile == HOSPITAL)
		{
			city.hospitalCount++;

			if (city.cityTime % 16 == 0)
			{
				repairZone(HOSPITAL, 3);
			}
			if (city.needHospital == -1)  // excesso de hospitais na cidade
			{
				if (PRNG.nextInt(21) == 0)
				{
					zonePlop(RESCLR);
				}
			}
		}
		else if (tile == CHURCH)
		{
			city.churchCount++;

			if (city.cityTime % 16 == 0)
			{
				repairZone(CHURCH, 3);
			}
			if (city.needChurch == -1) // excesso de igrejas na cidade
			{
				if (PRNG.nextInt(21) == 0)
				{
					zonePlop(RESCLR);
				}
			}
		}
	}

	/**
	 * Regenera gradualmente os tiles periféricos de uma grande edificação ou serviço
	 * público que tenham sido danificados (por exemplo, após um incêndio ou demolição
	 * parcial), restaurando o desenho completo a partir do tile central preservado.
	 *
	 * <p>O índice do tile noroeste é calculado como {@code zoneCenter - 1 - zoneSize},
	 * aproveitando o fato de o tile chave das zonas ficar na posição relativa {@code (1, 1)}
	 * dentro da grade {@code zoneSize x zoneSize}. São preservados (não sobrescritos) o
	 * próprio centro da zona, tiles animados e tiles indestrutíveis (entulho, radiação,
	 * fogo ou inundação).
	 *
	 * @param zoneCenter identificador do tile central ("chave") da zona.
	 * @param zoneSize dimensão lateral da zona quadrada (entre 3 e 6 tiles).
	 */
	void repairZone(char zoneCenter, int zoneSize)
	{
		// a partir do tile central na posição (1,1), calcula o identificador do tile noroeste (0,0)
		int zoneBase = zoneCenter - 1 - zoneSize;

		for (int y = 0; y < zoneSize; y++)
		{
			for (int x = 0; x < zoneSize; x++, zoneBase++)
			{
				int xx = xpos - 1 + x;
				int yy = ypos - 1 + y;

				if (city.testBounds(xx, yy))
				{
					int thCh = city.getTile(xx, yy);
					if (isZoneCenter(thCh)) {
						continue;
					}

					if (isAnimated(thCh))
						continue;

					if (!isIndestructible(thCh))
					{  // restaura apenas se não for entulho, radiação, fogo ou inundação

						city.setTile(xx,yy,(char) zoneBase);
					}
				}
			}
		}
	}

	/**
	 * Simula o tile central de uma zona comercial ({@link B#COMMERCIAL}).
	 *
	 * <p>Ciclo de avaliação da zona comercial:
	 * <ol>
	 *   <li>verifica energia e acumula contagem/população comercial ({@code comPop});</li>
	 *   <li>se {@code tpop > rand(0..5)}, executa simulação de tráfego ({@link #makeTraffic(ZoneType)}).
	 *       Se não houver estrada no perímetro ({@code trafficGood == -1}), a zona sofre
	 *       decaimento imediato ({@link #doCommercialOut(int, int)});</li>
	 *   <li>em 1/8 dos ciclos, combina demanda global ({@code city.comValve}) com atratividade
	 *       local ({@link #evalCommercial(int)}), forçando {@code zscore = -500} se sem energia.
	 *       Cresce ({@link #doCommercialIn(int, int)}) somente se o tráfego teve sucesso
	 *       ({@code trafficGood != 0}), {@code zscore > -350} e passar no limiar estocástico
	 *       {@code zscore - 26380 > rand(-32768..32767)}; encolhe se {@code zscore < 350}
	 *       e {@code zscore + 26380 < rand(-32768..32767)}.</li>
	 * </ol>
	 */
	void doCommercial()
	{
		boolean powerOn = checkZonePower();
		city.comZoneCount++;

		int tpop = commercialZonePop(tile);
		city.comPop += tpop;

		int trafficGood;
		if (tpop > PRNG.nextInt(6))
		{
			trafficGood = makeTraffic(ZoneType.COMMERCIAL);
		}
		else
		{
			trafficGood = 1;
		}

		if (trafficGood == -1)
		{
			// Sem acesso viário no perímetro: decai um nível de densidade
			int value = getCRValue();
			doCommercialOut(tpop, value);
			return;
		}

		if (PRNG.nextInt(8) == 0)
		{
			int locValve = evalCommercial(trafficGood);
			int zscore = city.comValve + locValve;

			if (!powerOn)
				zscore = -500;

			// Crescimento estocástico: exige tráfego bem-sucedido e pontuação acima do limiar
			if (trafficGood != 0 &&
				zscore > -350 &&
				zscore - 26380 > (PRNG.nextInt(0x10000)-0x8000))
			{
				int value = getCRValue();
				doCommercialIn(tpop, value);
				return;
			}

			// Decaimento estocástico quando a demanda combinada é baixa ou negativa
			if (zscore < 350 && zscore + 26380 < (PRNG.nextInt(0x10000)-0x8000))
			{
				int value = getCRValue();
				doCommercialOut(tpop, value);
			}
		}
	}

	/**
	 * Simula o tile central de uma zona industrial ({@link B#INDUSTRIAL}).
	 *
	 * <p>Segue estrutura análoga à da zona comercial, mas com duas diferenças importantes:
	 * <ol>
	 *   <li>não depende de valor de terreno ({@link #getCRValue()}) — sorteia apenas
	 *       entre duas variantes visuais ({@code PRNG.nextInt(2)}) ao crescer ou encolher;</li>
	 *   <li>para crescer, não exige {@code trafficGood != 0} (basta existir estrada no
	 *       perímetro, pois {@code trafficGood == -1} já causa retorno antecipado com
	 *       decaimento via {@link #doIndustrialOut(int, int)}).</li>
	 * </ol>
	 */
	void doIndustrial()
	{
		boolean powerOn = checkZonePower();
		city.indZoneCount++;

		int tpop = industrialZonePop(tile);
		city.indPop += tpop;

		int trafficGood;
		if (tpop > PRNG.nextInt(6))
		{
			trafficGood = makeTraffic(ZoneType.INDUSTRIAL);
		}
		else
		{
			trafficGood = 1;
		}

		if (trafficGood == -1)
		{
			// Sem acesso rodoviário/ferroviário no perímetro: reduz atividade industrial
			doIndustrialOut(tpop, PRNG.nextInt(2));
			return;
		}

		if (PRNG.nextInt(8) == 0)
		{
			int locValve = evalIndustrial(trafficGood);
			int zscore = city.indValve + locValve;

			if (!powerOn)
				zscore = -500;

			if (zscore > -350 &&
				zscore - 26380 > (PRNG.nextInt(0x10000)-0x8000))
			{
				int value = PRNG.nextInt(2);
				doIndustrialIn(tpop, value);
				return;
			}

			if (zscore < 350 && zscore + 26380 < (PRNG.nextInt(0x10000)-0x8000))
			{
				int value = PRNG.nextInt(2);
				doIndustrialOut(tpop, value);
			}
		}
	}

	/**
	 * Simula o tile central de uma zona residencial ({@link B#RESIDENTIAL}).
	 *
	 * <p>Particularidades do ciclo residencial:
	 * <ul>
	 *   <li>quando o centro ainda é {@code RESCLR}, a população ({@code tpop}) é contada
	 *       pelo número de casinhas individuais ao redor ({@code city.doFreePop}); caso
	 *       contrário, provém do prédio residencial ({@code residentialZonePop});</li>
	 *   <li>zonas {@code RESCLR} são avaliadas em todos os ciclos (enquanto prédios já
	 *       formados são reavaliados em 1/8 dos ciclos), acelerando a ocupação inicial;</li>
	 *   <li>se a zona estiver totalmente vazia ({@code tpop == 0}) e favorável ao crescimento,
	 *       há 25% de chance de chamar {@link #makeHospital()} para suprir demanda por
	 *       hospital ou igreja antes de construir casas.</li>
	 * </ul>
	 */
	void doResidential()
	{
		boolean powerOn = checkZonePower();
		city.resZoneCount++;

		int tpop; // população atual desta zona residencial
		if (tile == RESCLR)
		{
			tpop = city.doFreePop(xpos, ypos);
		}
		else
		{
			tpop = residentialZonePop(tile);
		}

		city.resPop += tpop;

		int trafficGood;
		if (tpop > PRNG.nextInt(36))
		{
			trafficGood = makeTraffic(ZoneType.RESIDENTIAL);
		}
		else
		{
			trafficGood = 1;
		}

		if (trafficGood == -1)
		{
			// Sem estrada/ferrovia no perímetro: moradores abandonam a zona
			int value = getCRValue();
			doResidentialOut(tpop, value);
			return;
		}

		if (tile == RESCLR || PRNG.nextInt(8) == 0)
		{
			int locValve = evalResidential(trafficGood);
			int zscore = city.resValve + locValve;

			if (!powerOn)
				zscore = -500;

			if (zscore > -350 && zscore - 26380 > (PRNG.nextInt(0x10000)-0x8000))
			{
				// Zona vazia com demanda positiva pode dar lugar a hospital ou igreja
				if (tpop == 0 && PRNG.nextInt(4) == 0)
				{
					makeHospital();
					return;
				}

				int value = getCRValue();
				doResidentialIn(tpop, value);
				return;
			}

			if (zscore < 350 && zscore + 26380 < (PRNG.nextInt(0x10000)-0x8000))
			{
				int value = getCRValue();
				doResidentialOut(tpop, value);
			}
		}
	}

	/**
	 * Avalia a adequação de construir uma casa individual (1x1) nas coordenadas
	 * {@code (x, y)} dentro de uma zona residencial aberta ({@code RESCLR}).
	 *
	 * <p>O lote precisa estar livre ({@code DIRT} ou tile de terreno residencial limpo).
	 * Começa com pontuação {@code 1} e soma {@code +1} para cada vizinho ortogonal que
	 * seja estrada ou ferrovia, privilegiando lotes voltados para a rua.
	 *
	 * @param x coordenada X do lote candidato.
	 * @param y coordenada Y do lote candidato.
	 * @return inteiro positivo indicando um bom local (maior = melhor acesso viário),
	 *         ou {@code -1} se o lote não estiver livre.
	 */
	int evalLot(int x, int y)
	{
		// verifica se o lote está desocupado
		int aTile = city.getTile(x,y);
		if (aTile != DIRT && !isResidentialClear(aTile)) {
			return -1;
		}

		int score = 1;

		final int [] DX = { 0, 1, 0, -1 };
		final int [] DY = { -1, 0, 1, 0 };
		for (int z = 0; z < 4; z++)
		{
			int xx = x + DX[z];
			int yy = y + DY[z];

			// procura estrada ou ferrovia adjacente para bonificar o lote
			if (city.testBounds(xx, yy)) {
				int tmp = city.getTile(xx, yy);
				if (isRoadAny(tmp) || isRail(tmp))
				{
					score++;
				}
			}
		}

		return score;
	}

	/**
	 * Constrói uma única casa (1x1) em um dos 8 lotes ao redor do centro da zona
	 * residencial atual, escolhendo a posição melhor pontuada por {@link #evalLot(int, int)}.
	 *
	 * @param value faixa de valor do terreno ({@code 0..3}), que seleciona o padrão
	 *              arquitetônico da casa (3 variações gráficas por faixa, total 12).
	 */
	private void buildHouse(int value)
	{
		assert value >= 0 && value <= 3;

		// Deslocamentos dos 8 lotes periféricos (índices 1..8) em torno do centro (0)
		final int [] ZeX = { 0, -1, 0, 1, -1, 1, -1, 0, 1 };
		final int [] ZeY = { 0, -1, -1, -1, 0, 0, 1, 1, 1 };

		int bestLoc = 0;
		int hscore = 0;

		for (int z = 1; z < 9; z++)
		{
			int xx = xpos + ZeX[z];
			int yy = ypos + ZeY[z];

			if (city.testBounds(xx, yy))
			{
				int score = evalLot(xx, yy);

				if (score != 0)
				{
					if (score > hscore)
					{
						hscore = score;
						bestLoc = z;
					}

					// Desempate aleatório para variar a ordem visual de preenchimento
					if ((score == hscore) && PRNG.nextInt(8) == 0)
					{
						bestLoc = z;
					}
				}
			}
		}

		if (bestLoc != 0)
		{
			int xx = xpos + ZeX[bestLoc];
			int yy = ypos + ZeY[bestLoc];
			int houseNumber = value * 3 + PRNG.nextInt(3);
			assert houseNumber >= 0 && houseNumber < 12;

			assert city.testBounds(xx, yy);
			city.setTile(xx, yy, (char)(HOUSE + houseNumber));
		}
	}

	/**
	 * Promove o crescimento de uma zona comercial em 1 nível de densidade (até o nível 5),
	 * desde que a população atual não exceda o teto permitido pelo valor local do terreno
	 * ({@code getLandValue / 32}), registrando o avanço na taxa de crescimento ({@link #adjustROG(int)}).
	 *
	 * @param pop população/densidade comercial atual ({@code 0..5}).
	 * @param value faixa de valor do terreno ({@code 0..3}).
	 */
	private void doCommercialIn(int pop, int value)
	{
		int z = city.getLandValue(xpos, ypos) / 32;
		if (pop > z)
			return;

		if (pop < 5)
		{
			comPlop(pop, value);
			adjustROG(8);
		}
	}

	/**
	 * Promove o crescimento de uma zona industrial em 1 nível de densidade (até o nível 4)
	 * e registra o crescimento na taxa de crescimento regional ({@link #adjustROG(int)}).
	 *
	 * @param pop população/densidade industrial atual ({@code 0..4}).
	 * @param value variante visual industrial ({@code 0} ou {@code 1}).
	 */
	private void doIndustrialIn(int pop, int value)
	{
		if (pop < 4)
		{
			indPlop(pop, value);
			adjustROG(8);
		}
	}

	/**
	 * Promove o crescimento de uma zona residencial, bloqueando o desenvolvimento caso
	 * a poluição local seja severa ({@code > 128}).
	 *
	 * <p>Progressão de densidade residencial:
	 * <ol>
	 *   <li>enquanto {@code tile == RESCLR} e {@code pop < 8}, constrói casinhas individuais
	 *       via {@link #buildHouse(int)} ({@code ROG +1});</li>
	 *   <li>com as 8 casas preenchidas, se a densidade populacional do entorno ultrapassar
	 *       {@code 64}, consolida a zona no primeiro prédio 3x3 ({@code density = 0}, pop 16);</li>
	 *   <li>para prédios existentes com {@code pop < 40}, evolui para o próximo nível de
	 *       prédio residencial ({@code pop / 8 - 1}) até a densidade máxima.</li>
	 * </ol>
	 *
	 * @param pop população residencial atual da zona.
	 * @param value faixa de valor do terreno ({@code 0..3}).
	 */
	private void doResidentialIn(int pop, int value)
	{
		assert value >= 0 && value <= 3;

		int z = city.pollutionMem[ypos/2][xpos/2];
		if (z > 128)
			return;

		if (tile == RESCLR)
		{
			if (pop < 8)
			{
				buildHouse(value);
				adjustROG(1);
				return;
			}

			if (city.getPopulationDensity(xpos, ypos) > 64)
			{
				residentialPlop(0, value);
				adjustROG(8);
				return;
			}
			return;
		}

		if (pop < 40)
		{
			residentialPlop(pop / 8 - 1, value);
			adjustROG(8);
		}
	}

	/**
	 * Calcula o tile central da zona comercial correspondente à combinação
	 * {@code (density, value)} na tabela de tiles (5 níveis por classe de valor,
	 * 9 tiles por zona 3x3 a partir de {@code CZB}) e desenha a zona no mapa.
	 *
	 * @param density índice de densidade comercial ({@code 0..4}).
	 * @param value faixa de valor do terreno ({@code 0..3}).
	 */
	void comPlop(int density, int value)
	{
		int base = (value * 5 + density) * 9 + CZB;
		zonePlop(base);
	}

	/**
	 * Calcula o tile central da zona industrial correspondente à combinação
	 * {@code (density, value)} (4 níveis por variante, 9 tiles por zona a partir
	 * de {@code IZB}) e desenha a zona no mapa.
	 *
	 * @param density índice de densidade industrial ({@code 0..3}).
	 * @param value variante visual industrial ({@code 0..1}).
	 */
	void indPlop(int density, int value)
	{
		int base = (value * 4 + density) * 9 + IZB;
		zonePlop(base);
	}

	/**
	 * Calcula o tile central do prédio residencial correspondente à combinação
	 * {@code (density, value)} (4 níveis de prédio por classe de valor, 9 tiles por
	 * zona a partir de {@code RZB}) e desenha a zona no mapa.
	 *
	 * @param density índice de densidade do prédio residencial ({@code 0..3}).
	 * @param value faixa de valor do terreno ({@code 0..3}).
	 */
	void residentialPlop(int density, int value)
	{
		int base = (value * 4 + density) * 9 + RZB;
		zonePlop(base);
	}

	/**
	 * Executa o decaimento de uma zona comercial em 1 nível de densidade, revertendo-a
	 * para terreno comercial vazio ({@code COMCLR}) quando {@code pop == 1}.
	 *
	 * @param pop população/densidade comercial atual.
	 * @param value faixa de valor do terreno ({@code 0..3}).
	 */
	private void doCommercialOut(int pop, int value)
	{
		if (pop > 1)
		{
			comPlop(pop-2, value);
			adjustROG(-8);
		}
		else if (pop == 1)
		{
			zonePlop(COMCLR);
			adjustROG(-8);
		}
	}

	/**
	 * Executa o decaimento de uma zona industrial em 1 nível de densidade, revertendo-a
	 * para terreno industrial vazio ({@code INDCLR}) quando {@code pop == 1}.
	 *
	 * @param pop população/densidade industrial atual.
	 * @param value variante visual industrial ({@code 0..1}).
	 */
	private void doIndustrialOut(int pop, int value)
	{
		if (pop > 1)
		{
			indPlop(pop-2, value);
			adjustROG(-8);
		}
		else if (pop == 1)
		{
			zonePlop(INDCLR);
			adjustROG(-8);
		}
	}

	/**
	 * Executa o decaimento gradual de uma zona residencial conforme sua população atual:
	 * <ul>
	 *   <li>se {@code pop > 16}: rebaixa o prédio 3x3 para um nível de densidade inferior;</li>
	 *   <li>se {@code pop == 16}: desfaz o prédio voltando para {@code RESCLR} no centro
	 *       (preservando o estado elétrico) cercado por 8 casinhas individuais;</li>
	 *   <li>se {@code 0 < pop < 16}: remove uma única casinha e restaura o tile de borda
	 *       correspondente da zona residencial limpa usando o mapa {@code Brdr}.</li>
	 * </ul>
	 *
	 * @param pop população residencial atual da zona.
	 * @param value faixa de valor do terreno ({@code 0..3}).
	 */
	private void doResidentialOut(int pop, int value)
	{
		assert value >= 0 && value < 4;

		// Mapeamento de deslocamento de borda da grade 3x3 (percorrida em ordem coluna-linha)
		final char [] Brdr = { 0, 3, 6, 1, 4, 7, 2, 5, 8 };

		if (pop == 0)
			return;

		if (pop > 16)
		{
			// rebaixa para uma zona residencial 3x3 de menor densidade
			residentialPlop((pop-24) / 8, value);
			adjustROG(-8);
			return;
		}

		if (pop == 16)
		{
			// rebaixa de prédio 3x3 completo para 8 casinhas individuais ao redor de RESCLR

			boolean pwr = city.isTilePowered(xpos, ypos);
			city.setTile(xpos, ypos, RESCLR);
			city.setTilePower(xpos, ypos, pwr);

			for (int x = xpos-1; x <= xpos+1; x++)
			{
				for (int y = ypos-1; y <= ypos+1; y++)
				{
					if (city.testBounds(x,y))
					{
						if (!(x == xpos && y == ypos))
						{
							// escolhe uma casinha aleatória compatível com o valor do terreno
							int houseNumber = value * 3 + PRNG.nextInt(3);
							city.setTile(x, y, (char) (HOUSE + houseNumber));
						}
					}
				}
			}

			adjustROG(-8);
			return;
		}

		if (pop < 16)
		{
			// remove uma única casinha individual e restaura a borda vazia de RESCLR
			adjustROG(-1);
			int z = 0;

			for (int x = xpos-1; x <= xpos+1; x++)
			{
				for (int y = ypos-1; y <= ypos+1; y++)
				{
					if (city.testBounds(x,y))
					{
						int loc = city.map[y][x] & LOMASK;
						if (loc >= LHTHR && loc <= HHTHR)
						{ // casinha encontrada: restaura o tile correspondente da zona limpa
							city.setTile(x, y, (char)(Brdr[z] + RESCLR - 4));
							return;
						}
					}
					z++;
				}
			}
		}
	}

	/**
	 * Avalia a atratividade local da posição atual para uma zona comercial.
	 *
	 * @param traf resultado da simulação de tráfego ({@code < 0} penaliza severamente).
	 * @return inteiro entre {@code -3000} e {@code 3000}, com o mesmo significado de
	 *         {@link #evalResidential(int)} (baseado em {@code city.comRate}, que premia
	 *         proximidade ao centro urbano).
	 */
	int evalCommercial(int traf)
	{
		if (traf < 0)
			return -3000;

		return city.comRate[ypos/8][xpos/8];
	}

	/**
	 * Avalia a atratividade local da posição atual para uma zona industrial.
	 *
	 * <p>Indústrias são indiferentes ao valor do terreno e à poluição, sofrendo
	 * penalidade local apenas quando não há acesso viário ({@code traf < 0}).
	 *
	 * @param traf resultado da simulação de tráfego.
	 * @return {@code -1000} se não houver acesso viário; {@code 0} caso contrário.
	 */
	int evalIndustrial(int traf)
	{
		if (traf < 0)
			return -1000;
		else
			return 0;
	}

	/**
	 * Avalia a atratividade local da posição atual para uma zona residencial,
	 * combinando o valor do terreno descontado da poluição local e reescalando para
	 * o intervalo {@code [-3000, +3000]}.
	 *
	 * @param traf resultado da simulação de tráfego.
	 * @return inteiro entre {@code -3000} e {@code 3000}: valores mais altos aumentam
	 *         a chance de CRESCIMENTO; valores mais baixos favorecem o DECAIMENTO.
	 */
	int evalResidential(int traf)
	{
		if (traf < 0)
			return -3000;

		int value = city.getLandValue(xpos, ypos);
		value -= city.pollutionMem[ypos/2][xpos/2];

		if (value < 0)
			value = 0;    // limita inferiormente em 0
		else
			value *= 32;

		if (value > 6000)
			value = 6000; // limita superiormente em 6000

		return value - 3000;
	}

	/**
	 * Classifica a posição residencial ou comercial atual em uma das 4 faixas de
	 * valor líquido do terreno ({@code 0..3}), descontando a poluição local.
	 *
	 * @return inteiro de {@code 0} (menor valor / padrão simples) até {@code 3}
	 *         (maior valor / alto padrão).
	 */
	int getCRValue()
	{
		int lval = city.getLandValue(xpos, ypos);
		lval -= city.pollutionMem[ypos/2][xpos/2];

		if (lval < 30)
			return 0;

		if (lval < 80)
			return 1;

		if (lval < 150)
			return 2;

		return 3;
	}

	/**
	 * Registra a variação populacional recente da zona no mapa de taxa de crescimento
	 * ({@code city.rateOGMem}, em resolução 1:8).
	 *
	 * <p>Um ajuste de {@code +/- 1} corresponde a uma casinha individual, enquanto
	 * {@code +/- 8} corresponde a um nível completo de prédio 3x3.
	 *
	 * @param amount variação positiva (crescimento) ou negativa (encolhimento) a acumular.
	 */
	void adjustROG(int amount)
	{
		city.rateOGMem[ypos/8][xpos/8] += 4*amount;
	}

	/**
	 * Desenha os 16 tiles (grade 4x4) de um estádio (vazio ou com jogo em andamento)
	 * e mantém o centro energizado.
	 *
	 * @param zoneCenter tile central desejado ({@code STADIUM} ou {@code FULLSTADIUM}).
	 */
	void drawStadium(int zoneCenter)
	{
		int zoneBase = zoneCenter - 1 - 4;

		for (int y = 0; y < 4; y++)
		{
			for (int x = 0; x < 4; x++)
			{
				city.setTile(xpos - 1 + x, ypos - 1 + y, (char)zoneBase);
				zoneBase++;
			}
		}
		city.setTilePower(xpos, ypos, true);
	}

	/**
	 * Configura e dispara a simulação de rota de tráfego ({@link TrafficGen#makeTraffic()})
	 * partindo do centro da zona atual {@code (xpos, ypos)}.
	 *
	 * @param zoneType tipo da zona de origem (residencial, comercial ou industrial).
	 * @return {@code 1} se o tráfego encontrou destino válido, {@code 0} se há estrada
	 *         mas não alcançou destino, ou {@code -1} se nenhuma estrada foi encontrada
	 *         no perímetro.
	 */
	int makeTraffic(ZoneType zoneType)
	{
		traffic.mapX = xpos;
		traffic.mapY = ypos;
		traffic.sourceZone = zoneType;
		return traffic.makeTraffic();
	}
}
