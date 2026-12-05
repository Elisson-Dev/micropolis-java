// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.gui;

import java.awt.*;
import java.awt.event.*;
import javax.swing.*;
import javax.swing.event.*;
import java.text.NumberFormat;
import java.util.*;

import micropolisj.engine.*;
import static micropolisj.gui.MainWindow.formatFunds;
import static micropolisj.gui.MainWindow.formatGameDate;

/**
 * Caixa de diálogo interativa de controle do orçamento anual da cidade ({@link JDialog}).
 *
 * <p>Permite ao prefeito ajustar em tempo real a alíquota de impostos ({@link JSpinner}
 * de 0% a 20%) e o percentual de financiamento de cada departamento público (estradas,
 * polícia e bombeiros via {@link JSlider} de 0% a 100%), exibindo imediatamente a projeção
 * de receitas e despesas recalculada por {@link Micropolis#generateBudget()}.
 *
 * <p>Sua interface Swing é empilhada verticalmente em um {@link Box} ({@link BoxLayout#Y_AXIS})
 * dividido por {@link JSeparator} em quatro seções organizadas com {@link GridBagLayout}:
 * <ol>
 *   <li><b>Arrecadação de impostos</b> ({@link #makeTaxPane}): seletor de alíquota e receita anual estimada;</li>
 *   <li><b>Financiamento de serviços</b> ({@link #makeFundingRatesPane}): controles deslizantes,
 *       verba solicitada e verba efetivamente alocada para estradas, polícia e bombeiros;</li>
 *   <li><b>Balanço financeiro</b> ({@link #makeBalancePane}): demonstrativo dos dois últimos
 *       períodos de {@link Micropolis#financialHistory}, detalhando saldo inicial, impostos,
 *       despesas de capital (obras), despesas operacionais e saldo final;</li>
 *   <li><b>Opções de simulação</b> ({@link #makeOptionsPane}): alternância de orçamento automático
 *       e pausa do jogo.</li>
 * </ol>
 *
 * <p>Os valores originais de impostos e percentuais são salvos na abertura para permitir
 * reversão imediata pelo botão "Restaurar" ({@link #onResetClicked()}).
 */
public class BudgetDialog extends JDialog
{
	/** Motor de simulação cujos parâmetros fiscais estão sendo editados. */
	Micropolis engine;

	/** Controle numérico giratório para a taxa de impostos (0% a 20%). */
	JSpinner taxRateEntry;
	/** Cópia de segurança da alíquota de imposto ao abrir o diálogo (usada no botão Restaurar). */
	int origTaxRate;
	/** Cópia de segurança da fração de verba de estradas ao abrir o diálogo. */
	double origRoadPct;
	/** Cópia de segurança da fração de verba dos bombeiros ao abrir o diálogo. */
	double origFirePct;
	/** Cópia de segurança da fração de verba da polícia ao abrir o diálogo. */
	double origPolicePct;

	/** Verba total solicitada para manutenção de estradas e trilhos. */
	JLabel roadFundRequest = new JLabel();
	/** Verba efetivamente alocada para estradas segundo o percentual e o caixa disponível. */
	JLabel roadFundAlloc = new JLabel();
	/** Controle deslizante (0% a 100%) de financiamento de estradas. */
	JSlider roadFundEntry;

	/** Verba total solicitada pelos departamentos de polícia. */
	JLabel policeFundRequest = new JLabel();
	/** Verba efetivamente alocada para a polícia. */
	JLabel policeFundAlloc = new JLabel();
	/** Controle deslizante (0% a 100%) de financiamento policial. */
	JSlider policeFundEntry;

	/** Verba total solicitada pelo corpo de bombeiros. */
	JLabel fireFundRequest = new JLabel();
	/** Verba efetivamente alocada para o corpo de bombeiros. */
	JLabel fireFundAlloc = new JLabel();
	/** Controle deslizante (0% a 100%) de financiamento dos bombeiros. */
	JSlider fireFundEntry;

	/** Rótulo com a estimativa de receita anual de impostos. */
	JLabel taxRevenueLbl = new JLabel();

	/** Pacote de textos localizados da interface gráfica (campo de instância para refletir trocas de idioma em tempo de execução). */
	final ResourceBundle strings = MainWindow.strings;

	/** Caixa de seleção para ativar/desativar o orçamento automático (sem abrir diálogo anual). */
	JCheckBox autoBudgetBtn = new JCheckBox(strings.getString("budgetdlg.auto_budget"));
	/** Caixa de seleção para pausar ou retomar a simulação ao confirmar o diálogo. */
	JCheckBox pauseBtn = new JCheckBox(strings.getString("budgetdlg.pause_game"));

	/**
	 * Aplica instantaneamente no motor {@link Micropolis} os valores atuais do {@link JSpinner}
	 * de impostos e dos três {@link JSlider} de financiamento, disparando o recálculo dos
	 * valores alocados sem sobrescrever a posição dos controles interativos.
	 */
	private void applyChange()
	{
		int newTaxRate = ((Number) taxRateEntry.getValue()).intValue();
		int newRoadPct = ((Number) roadFundEntry.getValue()).intValue();
		int newPolicePct = ((Number) policeFundEntry.getValue()).intValue();
		int newFirePct = ((Number) fireFundEntry.getValue()).intValue();

		engine.cityTax = newTaxRate;
		engine.roadPercent = (double)newRoadPct / 100.0;
		engine.policePercent = (double)newPolicePct / 100.0;
		engine.firePercent = (double)newFirePct / 100.0;

		loadBudgetNumbers(false);
	}

	/**
	 * Solicita ao motor uma projeção atualizada via {@link Micropolis#generateBudget()} e
	 * atualiza todos os rótulos de receitas, solicitações e alocações.
	 *
	 * @param updateEntries {@code true} para também reposicionar o spinner e os sliders
	 *        (na inicialização ou após restaurar); {@code false} durante arraste interativo
	 *        para evitar recursão de eventos {@link ChangeListener}
	 */
	private void loadBudgetNumbers(boolean updateEntries)
	{
		BudgetNumbers b = engine.generateBudget();
		if (updateEntries)
		{
		taxRateEntry.setValue(b.taxRate);
		roadFundEntry.setValue((int)Math.round(b.roadPercent*100.0));
		policeFundEntry.setValue((int)Math.round(b.policePercent*100.0));
		fireFundEntry.setValue((int)Math.round(b.firePercent*100.0));
		}

		taxRevenueLbl.setText(formatFunds(b.taxIncome));

		roadFundRequest.setText(formatFunds(b.roadRequest));
		roadFundAlloc.setText(formatFunds(b.roadFunded));

		policeFundRequest.setText(formatFunds(b.policeRequest));
		policeFundAlloc.setText(formatFunds(b.policeFunded));

		fireFundRequest.setText(formatFunds(b.fireRequest));
		fireFundAlloc.setText(formatFunds(b.fireFunded));
	}

	/**
	 * Compacta a largura preferencial de um {@link JSlider} para 80 pixels, preservando
	 * sua altura padrão do Look and Feel para manter o diálogo compacto.
	 *
	 * @param slider controle deslizante a ser ajustado
	 */
	static void adjustSliderSize(JSlider slider)
	{
		Dimension sz = slider.getPreferredSize();
		slider.setPreferredSize(
			new Dimension(80, sz.height)
			);
	}

	/**
	 * Constrói o diálogo de orçamento, salva os valores originais para possível reversão,
	 * conecta um {@link ChangeListener} compartilhado a todos os controles interativos e
	 * monta o layout completo com suporte à tecla {@code ESC} para fechamento.
	 *
	 * @param owner janela proprietária do diálogo
	 * @param engine motor de simulação da cidade
	 */
	public BudgetDialog(Window owner, Micropolis engine)
	{
		super(owner);
		setTitle(strings.getString("budgetdlg.title"));

		this.engine = engine;
		this.origTaxRate = engine.cityTax;
		this.origRoadPct = engine.roadPercent;
		this.origFirePct = engine.firePercent;
		this.origPolicePct = engine.policePercent;

		// Configura o controle numérico da taxa de impostos (valor inicial 7%, faixa 0%..20%, passo 1%)
		taxRateEntry = new JSpinner(new SpinnerNumberModel(7,0,20,1));

		// Controles deslizantes (0% a 100%) para definir os níveis de financiamento de cada serviço
		roadFundEntry = new JSlider(JSlider.HORIZONTAL, 0, 100, 100);
		adjustSliderSize(roadFundEntry);
		fireFundEntry = new JSlider(JSlider.HORIZONTAL, 0, 100, 100);
		adjustSliderSize(fireFundEntry);
		policeFundEntry = new JSlider(JSlider.HORIZONTAL, 0, 100, 100);
		adjustSliderSize(policeFundEntry);

		// Listener único: qualquer ajuste nos controles recalcula o orçamento imediatamente
		ChangeListener change = new ChangeListener() {
		public void stateChanged(ChangeEvent ev) {
			applyChange();
		}
		};
		taxRateEntry.addChangeListener(change);
		roadFundEntry.addChangeListener(change);
		fireFundEntry.addChangeListener(change);
		policeFundEntry.addChangeListener(change);

		Box mainBox = new Box(BoxLayout.Y_AXIS);
		mainBox.setBorder(BorderFactory.createEmptyBorder(8,8,8,8));
		add(mainBox, BorderLayout.CENTER);

		mainBox.add(makeTaxPane());

		JSeparator sep = new JSeparator(SwingConstants.HORIZONTAL);
		mainBox.add(sep);

		mainBox.add(makeFundingRatesPane());

		JSeparator sep1 = new JSeparator(SwingConstants.HORIZONTAL);
		mainBox.add(sep1);

		mainBox.add(makeBalancePane());

		JSeparator sep2 = new JSeparator(SwingConstants.HORIZONTAL);
		mainBox.add(sep2);

		mainBox.add(makeOptionsPane());

		JPanel buttonPane = new JPanel();
		add(buttonPane, BorderLayout.SOUTH);

		JButton continueBtn = new JButton(strings.getString("budgetdlg.continue"));
		continueBtn.addActionListener(new ActionListener() {
			public void actionPerformed(ActionEvent ev) {
				onContinueClicked();
			}});
		buttonPane.add(continueBtn);

		JButton resetBtn = new JButton(strings.getString("budgetdlg.reset"));
		resetBtn.addActionListener(new ActionListener() {
			public void actionPerformed(ActionEvent ev) {
				onResetClicked();
			}});
		buttonPane.add(resetBtn);

		loadBudgetNumbers(true);
		setAutoRequestFocus_compat(false);
		pack();
		setDefaultCloseOperation(WindowConstants.DISPOSE_ON_CLOSE);
		setLocationRelativeTo(owner);
		// Registra a tecla ESC para fechar o diálogo sem precisar clicar em botões
		getRootPane().registerKeyboardAction(new ActionListener() {
			public void actionPerformed(ActionEvent evt) {
				dispose();
			}},
			KeyStroke.getKeyStroke(KeyEvent.VK_ESCAPE, 0),
			JComponent.WHEN_IN_FOCUSED_WINDOW);
	}

	/**
	 * Define {@code setAutoRequestFocus} por reflexão para manter compatibilidade com
	 * versões anteriores ao Java 7, evitando que o diálogo roube o foco abruptamente
	 * quando aberto automaticamente na virada de ano.
	 *
	 * @param v valor booleano a repassar para {@code Window.setAutoRequestFocus(boolean)}
	 */
	private void setAutoRequestFocus_compat(boolean v)
	{
		try
		{
			if (super.getClass().getMethod("setAutoRequestFocus", boolean.class) != null) {
				super.setAutoRequestFocus(v);
			}
		}
		catch (NoSuchMethodException e) {
			// Ignorado com segurança em JVMs mais antigas que não possuem o método
		}
	}

	/**
	 * Monta a grade ({@link GridBagLayout}) com os controles deslizantes de verba de
	 * estradas, polícia e bombeiros, comparando valor solicitado e valor alocado.
	 *
	 * @return painel Swing com os controles de financiamento departamental
	 */
	private JComponent makeFundingRatesPane()
	{
		JPanel fundingRatesPane = new JPanel(new GridBagLayout());
		fundingRatesPane.setBorder(BorderFactory.createEmptyBorder(8,0,8,0));

		// Quatro colunas: nome do serviço, slider de percentual, valor solicitado e valor alocado
		GridBagConstraints c0 = new GridBagConstraints();
		c0.gridx = 0;
		c0.weightx = 0.25;
		c0.anchor = GridBagConstraints.WEST;
		GridBagConstraints c1 = new GridBagConstraints();
		c1.gridx = 1;
		c1.weightx = 0.25;
		c1.anchor = GridBagConstraints.EAST;
		GridBagConstraints c2 = new GridBagConstraints();
		c2.gridx = 2;
		c2.weightx = 0.5;
		c2.anchor = GridBagConstraints.EAST;
		GridBagConstraints c3 = new GridBagConstraints();
		c3.gridx = 3;
		c3.weightx = 0.5;
		c3.anchor = GridBagConstraints.EAST;

		c1.gridy = c2.gridy = c3.gridy = 0;
		fundingRatesPane.add(new JLabel(strings.getString("budgetdlg.funding_level_hdr")), c1);
		fundingRatesPane.add(new JLabel(strings.getString("budgetdlg.requested_hdr")), c2);
		fundingRatesPane.add(new JLabel(strings.getString("budgetdlg.allocation_hdr")), c3);

		c0.gridy = c1.gridy = c2.gridy = c3.gridy = 1;
		fundingRatesPane.add(new JLabel(strings.getString("budgetdlg.road_fund")), c0);
		fundingRatesPane.add(roadFundEntry, c1);
		fundingRatesPane.add(roadFundRequest, c2);
		fundingRatesPane.add(roadFundAlloc, c3);

		c0.gridy = c1.gridy = c2.gridy = c3.gridy = 2;
		fundingRatesPane.add(new JLabel(strings.getString("budgetdlg.police_fund")), c0);
		fundingRatesPane.add(policeFundEntry, c1);
		fundingRatesPane.add(policeFundRequest, c2);
		fundingRatesPane.add(policeFundAlloc, c3);

		c0.gridy = c1.gridy = c2.gridy = c3.gridy = 3;
		fundingRatesPane.add(new JLabel(strings.getString("budgetdlg.fire_fund")), c0);
		fundingRatesPane.add(fireFundEntry, c1);
		fundingRatesPane.add(fireFundRequest, c2);
		fundingRatesPane.add(fireFundAlloc, c3);

		return fundingRatesPane;
	}

	/**
	 * Monta a seção inferior com as caixas de seleção de orçamento automático e pausa da simulação,
	 * sincronizando o estado inicial com as flags do motor.
	 *
	 * @return painel Swing de opções auxiliares
	 */
	private JComponent makeOptionsPane()
	{
		JPanel optionsPane = new JPanel(new GridBagLayout());
		optionsPane.setBorder(BorderFactory.createEmptyBorder(8,0,0,0));

		GridBagConstraints c0 = new GridBagConstraints();
		GridBagConstraints c1 = new GridBagConstraints();

		c0.gridx = 0;
		c1.gridx = 1;
		c0.anchor = c1.anchor = GridBagConstraints.WEST;
		c0.gridy = c1.gridy = 0;
		c0.weightx = c1.weightx = 0.5;
		optionsPane.add(autoBudgetBtn, c0);
		optionsPane.add(pauseBtn, c1);

		autoBudgetBtn.setSelected(engine.autoBudget);
		pauseBtn.setSelected(engine.simSpeed == Speed.PAUSED);

		return optionsPane;
	}

	/**
	 * Monta a seção superior dedicada à alíquota de impostos ({@link #taxRateEntry})
	 * e à projeção de receita anual ({@link #taxRevenueLbl}).
	 *
	 * @return painel Swing da seção tributária
	 */
	private JComponent makeTaxPane()
	{
		JPanel pane = new JPanel(new GridBagLayout());
		pane.setBorder(BorderFactory.createEmptyBorder(0,0,8,0));

		GridBagConstraints c0 = new GridBagConstraints();
		GridBagConstraints c1 = new GridBagConstraints();
		GridBagConstraints c2 = new GridBagConstraints();

		c0.gridx = 0;
		c0.anchor = GridBagConstraints.WEST;
		c0.weightx = 0.25;
		c1.gridx = 1;
		c1.anchor = GridBagConstraints.EAST;
		c1.weightx = 0.25;
		c2.gridx = 2;
		c2.anchor = GridBagConstraints.EAST;
		c2.weightx = 0.5;

		c0.gridy = c1.gridy = c2.gridy = 0;
		pane.add(new JLabel(strings.getString("budgetdlg.tax_rate_hdr")), c1);
		pane.add(new JLabel(strings.getString("budgetdlg.annual_receipts_hdr")), c2);

		c0.gridy = c1.gridy = c2.gridy = 1;
		pane.add(new JLabel(strings.getString("budgetdlg.tax_revenue")), c0);
		pane.add(taxRateEntry, c1);
		pane.add(taxRevenueLbl, c2);

		return pane;
	}

	/**
	 * Confirma as opções de orçamento automático e velocidade de simulação (pausa/normal)
	 * no motor e fecha a janela de diálogo.
	 */
	private void onContinueClicked()
	{
		if (autoBudgetBtn.isSelected() != engine.autoBudget) {
			engine.toggleAutoBudget();
		}
		if (pauseBtn.isSelected() && engine.simSpeed != Speed.PAUSED) {
			engine.setSpeed(Speed.PAUSED);
		}
		else if (!pauseBtn.isSelected() && engine.simSpeed == Speed.PAUSED) {
			engine.setSpeed(Speed.NORMAL);
		}

		dispose();
	}

	/**
	 * Desfaz todas as alterações feitas durante a abertura deste diálogo, restaurando a
	 * taxa de impostos e os percentuais originais de cada serviço e atualizando a tela.
	 */
	private void onResetClicked()
	{
		engine.cityTax = this.origTaxRate;
		engine.roadPercent = this.origRoadPct;
		engine.firePercent = this.origFirePct;
		engine.policePercent = this.origPolicePct;
		loadBudgetNumbers(true);
	}

	/**
	 * Monta a tabela de balanço financeiro dos dois períodos mais recentes registrados em
	 * {@link Micropolis#financialHistory}.
	 *
	 * <p>As despesas de capital (construções e demolições feitas pelo jogador) são deduzidas
	 * contabilmente pela identidade:
	 * {@code fluxoDeCaixa = saldoFinal - saldoInicial = impostos - despesasOperacionais - despesasDeCapital}.
	 *
	 * @return painel Swing contendo o demonstrativo contábil comparativo
	 */
	private JComponent makeBalancePane()
	{
		JPanel balancePane = new JPanel(new GridBagLayout());
		balancePane.setBorder(BorderFactory.createEmptyBorder(8,24,8,24));

		GridBagConstraints c0 = new GridBagConstraints();
		GridBagConstraints c1 = new GridBagConstraints();

		c0.anchor = GridBagConstraints.WEST;
		c0.weightx = 0.5;
		c0.gridx = 0;
		c0.gridy = 0;

		JLabel thLbl = new JLabel(strings.getString("budgetdlg.period_ending"));
		Font origFont = thLbl.getFont();
		Font headFont = origFont.deriveFont(Font.ITALIC);
		thLbl.setFont(headFont);
		thLbl.setForeground(Color.MAGENTA);
		balancePane.add(thLbl, c0);

		c0.gridy++;
		balancePane.add(new JLabel(strings.getString("budgetdlg.cash_begin")), c0);
		c0.gridy++;
		balancePane.add(new JLabel(strings.getString("budgetdlg.taxes_collected")), c0);
		c0.gridy++;
		balancePane.add(new JLabel(strings.getString("budgetdlg.capital_expenses")), c0);
		c0.gridy++;
		balancePane.add(new JLabel(strings.getString("budgetdlg.operating_expenses")), c0);
		c0.gridy++;
		balancePane.add(new JLabel(strings.getString("budgetdlg.cash_end")), c0);

		c1.anchor = GridBagConstraints.EAST;
		c1.weightx = 0.25;
		c1.gridx = 0;

		// Exibe até os 2 encerramentos anuais mais recentes (requer um registro anterior para calcular variação)
		for (int i = 0; i < 2; i++) {

			if (i + 1 >= engine.financialHistory.size()) {
				break;
			}

			Micropolis.FinancialHistory f = engine.financialHistory.get(i);
			Micropolis.FinancialHistory fPrior = engine.financialHistory.get(i+1);
			// Calcula o fluxo de caixa líquido e isola os gastos de capital (obras do prefeito)
			int cashFlow = f.totalFunds - fPrior.totalFunds;
			int capExpenses = -(cashFlow - f.taxIncome + f.operatingExpenses);

			c1.gridx++;
			c1.gridy = 0;

			thLbl = new JLabel(formatGameDate(f.cityTime-1));
			thLbl.setFont(headFont);
			thLbl.setForeground(Color.MAGENTA);
			balancePane.add(thLbl, c1);

			c1.gridy++;
			JLabel previousBalanceLbl = new JLabel();
			previousBalanceLbl.setText(formatFunds(fPrior.totalFunds));
			balancePane.add(previousBalanceLbl, c1);

			c1.gridy++;
			JLabel taxIncomeLbl = new JLabel();
			taxIncomeLbl.setText(formatFunds(f.taxIncome));
			balancePane.add(taxIncomeLbl, c1);

			c1.gridy++;
			JLabel capExpensesLbl = new JLabel();
			capExpensesLbl.setText(formatFunds(capExpenses));
			balancePane.add(capExpensesLbl, c1);

			c1.gridy++;
			JLabel opExpensesLbl = new JLabel();
			opExpensesLbl.setText(formatFunds(f.operatingExpenses));
			balancePane.add(opExpensesLbl, c1);

			c1.gridy++;
			JLabel newBalanceLbl = new JLabel();
			newBalanceLbl.setText(formatFunds(f.totalFunds));
			balancePane.add(newBalanceLbl, c1);
		}

		return balancePane;
	}
}
