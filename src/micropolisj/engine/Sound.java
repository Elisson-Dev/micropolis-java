// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

import java.net.URL;

/**
 * Enumeração dos efeitos sonoros que podem ser produzidos pelos eventos da cidade.
 * <p>
 * Seguindo a separação entre lógica e apresentação, o motor de simulação não
 * reproduz áudio diretamente: ele apenas emite notificações com valores deste
 * {@code enum}, cabendo à interface do usuário (front-end) carregar e tocar o
 * respectivo arquivo WAV quando o áudio estiver habilitado.
 */
public enum Sound
{
	/** Explosão de baixa intensidade (usada, por exemplo, em demolições menores ou incêndios). */
	EXPLOSION_LOW ("explosion-low"),
	/** Explosão de alta intensidade (desastres graves, colisões ou colapso nuclear). */
	EXPLOSION_HIGH("explosion-high"),
	/** Explosão combinada (reutiliza o recurso de áudio {@code explosion-low}). */
	EXPLOSION_BOTH("explosion-low"),
	/** Som de negação ou ação inválida executada pelo jogador. */
	UHUH          ("bop"),
	/** Som de alerta/desculpa quando uma operação não pode ser concluída (ex.: falta de verba). */
	SORRY         ("bop"),
	/** Som reproduzido ao construir uma zona, estrada, trilho ou estrutura. */
	BUILD         ("layzone"),
	/** Som de escavadeira/demolição (sem arquivo WAV associado nesta enumeração; tratado separadamente). */
	BULLDOZE      (null),
	/** Buzina grave de trânsito/navio. */
	HONKHONK_LOW  ("honkhonk-low"),
	/** Buzina de tom médio de trânsito/navio. */
	HONKHONK_MED  ("honkhonk-med"),
	/** Buzina aguda de trânsito/navio. */
	HONKHONK_HIGH ("honkhonk-high"),
	/** Buzina bem aguda de trânsito/navio. */
	HONKHONK_HI   ("honkhonk-hi"),
	/** Sirene de emergência (polícia/bombeiros). */
	SIREN         ("siren"),
	/** Ruído de tráfego intenso relatado na cidade. */
	HEAVYTRAFFIC  ("heavytraffic"),
	/** Rugido do monstro durante um ataque à cidade. */
	MONSTER       ("zombie-roar-5");

	/** Nome base do arquivo {@code .wav} (sem diretório nem extensão) localizado em {@code /sounds/}. */
	String wavName;

	/**
	 * Construtor interno que associa a constante sonora ao nome do arquivo de áudio.
	 *
	 * @param wavName nome base do arquivo WAV no classpath, ou {@code null} se não houver arquivo direto.
	 */
	private Sound(String wavName)
	{
		this.wavName = wavName;
	}

	/**
	 * Localiza no classpath a URL do arquivo de áudio {@code .wav} correspondente
	 * a este efeito sonoro.
	 *
	 * @return {@link URL} do recurso em {@code /sounds/<wavName>.wav}, ou
	 *         {@code null} caso o recurso não seja encontrado.
	 */
	public URL getAudioFile()
	{
		String n2 = "/sounds/"+wavName+".wav";
		URL u = Sound.class.getResource(n2);
		return u;
	}
}
