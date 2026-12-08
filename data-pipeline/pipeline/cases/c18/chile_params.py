"""The constants of the Chilean credit-risk satellites of C18 (BL-077): the series, the accounts, the dependence grids of Tables 4 to 7 of
Banco Central de Chile Working Paper 801, the sample windows, the scenario and the named conventions.

Nothing here is a result. The grids are transcribed from WP 801 (Martinez, Cifuentes and Becerra, 2017, printed pages 10 to 13); where a
sentence of the text differs from a table, the table as printed is followed and the divergence is listed in ``DIVERGENCES`` (and on the case
page). A named convention is a value the sources do not give, written with its value, its basis and the label ``convention``.
"""
from __future__ import annotations

from typing import Any

from . import params as P

T = P.text

# ------------------------------------------------------------------------------------------------ sources and series

BDE_FOLDER = "bcch-chile-satellites"
CMF_FOLDER = "cmf-balance"
#: the BDE series of the block: role -> (code, frequency, unit, title). Codes verified in the BDE catalogues (``raw/bcch-search``), 2026-11-15.
BDE_SERIES: dict[str, tuple[str, str, str, str]] = {
    "policy_rate": ("F022.TPM.TIN.D001.NO.Z.D", "daily", "percent per year", "Monetary policy rate (TPM)"),
    "consumer_rate": ("F022.CON.TIP.Z.NO.Z.M", "monthly", "percent per year", "Average interest rate of consumer credit, total, in pesos"),
    "mortgage_rate": ("F022.VIV.TIP.MA03.UF.Z.M", "monthly", "percent per year", "Average interest rate of housing credit over 3 years, in UF"),
    "dollar": ("F073.TCO.PRE.Z.D", "daily", "CLP per USD", "Observed dollar"),
    "uf": ("F073.UFF.PRE.Z.D", "daily", "CLP", "Unidad de fomento (UF)"),
    "imacec": ("F032.IMC.IND.Z.Z.EP18.Z.Z.0.M", "monthly", "index, 2018 = 100", "Imacec, linked series, original"),
    "imacec_sa": ("F032.IMC.IND.Z.Z.EP18.Z.Z.1.M", "monthly", "index, 2018 = 100", "Imacec, linked series, seasonally adjusted"),
    "gdp_sa": ("F032.PIB.FLU.R.CLP.EP18.Z.Z.1.T", "quarterly", "CLP billions, 2018 prices", "Gross domestic product, volume, 2018 reference, seasonally adjusted"),
    "gdp": ("F032.PIB.FLU.R.CLP.EP18.Z.Z.0.T", "quarterly", "CLP billions, 2018 prices", "Gross domestic product, volume, 2018 reference"),
    "unemployment": ("F049.DES.TAS.INE9.10.M", "monthly", "percent", "Unemployment rate, total, not adjusted, INE (rolling quarter)"),
    "unemployment_uch": ("F049.DES.TAS.UCH3.65.T", "quarterly", "percent", "Unemployment rate, University of Chile (Gran Santiago), current methodology"),
    "house_price": ("F034.IPV.FLU.BCCH.2008.0.T", "quarterly", "index, 2008 = 100", "House price index of the Banco Central de Chile"),
    "cpi_change": ("F074.IPC.VAR.Z.Z.C.M", "monthly", "percent per month", "CPI, general, historic monthly change"),
    "cpi_index_2023": ("F074.IPC.IND.Z.2023.C.M", "monthly", "index, 2023 average = 100", "CPI, general, index (cross-check of the splice)"),
}
#: the series observed from 2001-12 (the first CMF month); the CPI splice needs the monthly changes from the start of the sample
BDE_FIRST = "2001-01-01"
BDE_LAST = "2026-09-30"
CMF_FIRST = "2001-12"
CMF_LAST = "2026-09"
#: WP 801 calibrates on monthly data from 1997; the quarterly sample starts in 2002 Q1 (decision of BL-077), the by-portfolio CMF accounts only in 2008 Q1
FIRST_QUARTER = "2002-03-31"
LAST_QUARTER = "2026-09-30"
#: the first quarter whose stock of provisions, write-offs and loans exist by portfolio at the CMF (the 2008 chart): see ``cmf.ACCOUNTS``
CMF_PORTFOLIO_FIRST = "2008-03-31"
#: the IFRS 9 account chart (2022-01) and the quarter of the account change of the stock of provisions (2011-01)
IFRS9_QUARTER = "2022-03-31"
STOCK_BREAK_QUARTER = "2011-03-31"

PORTFOLIOS = ("commercial", "consumer", "housing")
PORTFOLIO_TEXT = {"commercial": T("Commercial", "Comercial"), "consumer": T("Consumer", "Consumo"), "housing": T("Housing", "Vivienda")}

# ------------------------------------------------------------------------------------------------ the variables

#: the macro variables a grid names: name -> (unit, definition)
MACRO = {
    "d_imacec_a": ("percent", T("Annual change of Imacec, the quarterly average of the monthly index against the same quarter a year before",
                                "Cambio anual del Imacec, el promedio trimestral del índice mensual contra el mismo trimestre del año anterior")),
    "d_imacec_m": ("percent", T("Quarterly change of Imacec (WP 801's monthly change, on the quarterly frequency)",
                                "Cambio trimestral del Imacec (el cambio mensual de WP 801, en frecuencia trimestral)")),
    "stir": ("percent per year", T("Short rate: the policy rate (TPM), quarterly mean", "Tasa corta: la tasa de política monetaria (TPM), promedio trimestral")),
    "mtir": ("percent per year", T("Medium rate: the consumer lending rate, quarterly mean", "Tasa media: la tasa de crédito de consumo, promedio trimestral")),
    "ltir": ("percent per year", T("Long rate: the housing lending rate over 3 years in UF, quarterly mean",
                                   "Tasa larga: la tasa de crédito de vivienda a más de 3 años en UF, promedio trimestral")),
    "d_fx_a": ("percent", T("Annual change of the observed dollar over the UF (TCO/UF), quarterly mean of the daily ratio",
                            "Cambio anual del dólar observado sobre la UF (TCO/UF), promedio trimestral de la razón diaria")),
    "unemployment": ("percent", T("Unemployment rate, quarterly mean of the monthly rate", "Tasa de desocupación, promedio trimestral de la tasa mensual")),
    "d_unemployment_m": ("percent", T("Quarterly percentage change of the unemployment rate", "Cambio porcentual trimestral de la tasa de desocupación")),
    "d_ipv_a": ("percent", T("Annual change of the real house price index", "Cambio anual del índice real de precios de vivienda")),
    "d_ipv_m": ("percent", T("Quarterly change of the real house price index", "Cambio trimestral del índice real de precios de vivienda")),
}
#: the financial variables of each portfolio (the endogenous ones)
FINANCIAL = {
    "prov": T("Net provisions rate: change of the stock of provisions over the loans of the previous quarter-end",
              "Tasa neta de provisiones: variación del stock de provisiones sobre las colocaciones del cierre trimestral anterior"),
    "wo": T("Write-off rate: write-offs of the quarter over the loans of the previous quarter-end",
            "Tasa de castigos: castigos del trimestre sobre las colocaciones del cierre trimestral anterior"),
    "loans": T("Loan growth: quarterly percentage change of the stock of loans", "Crecimiento de colocaciones: cambio porcentual trimestral del stock de colocaciones"),
}
#: the dummies: IFRS 9 step from 2022 Q1 on the provisions equations (the account chart), a pulse at 2011 Q1 for the new account of the provisions stock
IFRS9_DUMMY = "ifrs9_step"
STOCK_DUMMY = "stock_account_pulse"

#: Tables 5 to 7 of WP 801 less LTV (no public series) and terms of trade: the regressors of each equation.
#: ``own`` is the own lag (one quarter), ``loans`` and ``prov`` the other financial variable of the same portfolio (one quarter lag, convention C-FIN),
#: the rest are macro regressors, contemporaneous (the scenario supplies their path). ``omitted`` lists what the paper has and the block does not.
GRID: dict[str, dict[str, dict[str, Any]]] = {
    "prov": {   # Table 5: provisions expense net of write-offs over lagged loans
        "commercial": {"table": 5, "regressors": ["own", "loans", "d_imacec_a", "stir", "d_fx_a"], "omitted": []},
        "consumer": {"table": 5, "regressors": ["own", "loans", "d_imacec_a", "mtir", "d_unemployment_m"], "omitted": []},
        "housing": {"table": 5, "regressors": ["own", "loans", "d_imacec_a", "d_ipv_a"], "omitted": ["ln_ltv"]},
    },
    "wo": {     # Table 6: write-offs over lagged loans
        "commercial": {"table": 6, "regressors": ["own", "d_imacec_a", "unemployment"], "omitted": []},
        "consumer": {"table": 6, "regressors": ["own", "d_imacec_a", "unemployment"], "omitted": []},
        "housing": {"table": 6, "regressors": ["own", "unemployment"], "omitted": []},
    },
    "loans": {  # Table 7: loan growth
        "commercial": {"table": 7, "regressors": ["own", "prov", "d_imacec_m", "stir", "d_fx_a"], "omitted": []},
        "consumer": {"table": 7, "regressors": ["own", "prov", "d_imacec_a", "mtir"], "omitted": []},
        "housing": {"table": 7, "regressors": ["own", "prov", "d_imacec_a", "ltir", "d_ipv_m"], "omitted": []},
    },
}
EQUATIONS = [(var, port) for var in ("prov", "wo", "loans") for port in PORTFOLIOS]

#: the sign each regressor is expected to carry, declared before the fit (engine ``sensitivity_monotonicity`` checks them): a faster activity lowers
#: arrears, provisions and write-offs; higher rates, depreciation and unemployment raise them; growth of loans raises provisions; own persistence is positive
EXPECTED_SIGN = {
    "prov": {"intercept": "none", "own": "positive", "loans": "positive", "d_imacec_a": "negative", "stir": "positive", "mtir": "positive",
             "d_fx_a": "positive", "d_unemployment_m": "positive", "d_ipv_a": "negative", IFRS9_DUMMY: "none", STOCK_DUMMY: "none"},
    "wo": {"intercept": "none", "own": "positive", "d_imacec_a": "negative", "unemployment": "positive", IFRS9_DUMMY: "none", STOCK_DUMMY: "none"},
    "loans": {"intercept": "none", "own": "positive", "prov": "negative", "d_imacec_m": "positive", "d_imacec_a": "positive", "stir": "negative",
              "mtir": "negative", "ltir": "negative", "d_fx_a": "none", "d_ipv_m": "positive", IFRS9_DUMMY: "none", STOCK_DUMMY: "none"},
}

# ------------------------------------------------------------------------------------------------ the estimation

#: the own lag is one quarter; the BIC over one to four quarters is a sensitivity, never the choice (and never chosen on the projection)
OWN_LAG = 1
BIC_LAGS = (1, 2, 3, 4)
#: C-FIN: the other financial variable of a grid (loan growth in Table 5, the provisions variable in Table 7) enters one quarter lagged, so the system is
#: recursive (OLS equation by equation is consistent) and the projection is a forward simulation. WP 801's grids do not date these cells.
FINANCIAL_CROSS_LAG = 1
HORIZON_QUARTERS = 8
#: the pseudo out-of-sample check: fit to the quarter before the last 8, predict the last 8 on the realised regressors
HOLDOUT_QUARTERS = 8

# ------------------------------------------------------------------------------------------------ the scenario (the IEF reading of the backlog row)

SCENARIO_ID = "ief-2008-09-transposed"
#: the realised activity path of the episode (2008 Q3 to 2010 Q2) as the deviation from the quarter before it (2008 Q2)
EPISODE_REFERENCE = "2008-06-30"
EPISODE_FIRST = "2008-09-30"
SHORT_RATE_STEP_PP = 3.0     # +300 bp, held 8 quarters (WP 801 pp. 2-3)
LONG_RATE_STEP_PP = 1.0      # +100 bp, held 8 quarters
DEPRECIATION = 0.20          # 20 percent at the first quarter, held
#: the unemployment series the realised change is read on: the University of Chile survey (the only one that spans 2008 to 2010 under one methodology)
UNEMPLOYMENT_PATH_SERIES = "unemployment_uch"

#: the panel quantile satellite (BL-078 engine rung): the quantiles, the bootstrap
PANEL_TAUS = (0.10, 0.50, 0.90)
PANEL_BOOT = 200
PANEL_SEED = 1801
PANEL_LEVEL = 0.95
#: a bank enters the panel of a portfolio when it has at least this many quarters of the portfolio's net provisions rate
PANEL_MIN_QUARTERS = 24
#: the net provisions rate of a bank-quarter beyond this many median absolute deviations of its bank is a reporting break, listed and kept out of the panel
PANEL_OUTLIER_MADS = 12.0

MODEL_ID = "c18-chile-satellites-ols"
PANEL_MODEL_ID = "c18-chile-panel-quantile"

#: where the paper's text and its tables differ, or the data do not allow the paper's configuration: each is on the case page (BL-077 decisions)
DIVERGENCES: list[tuple[str, dict[str, str]]] = [
    ("table-5-over-text-rates", T("Provisions: the text of WP 801 (p. 10) has the provisions of the three portfolios depend on the short, medium and long rate "
                                  "respectively; Table 5 has the short rate for the commercial portfolio, the medium rate for consumer and no long rate for housing "
                                  "(house prices and LTV instead). The table as printed is followed.",
                                  "Provisiones: el texto de WP 801 (p. 10) hace depender las provisiones de las tres carteras de la tasa corta, media y larga "
                                  "respectivamente; el Cuadro 5 tiene la tasa corta para la cartera comercial, la media para consumo y ninguna tasa larga para vivienda "
                                  "(precios de vivienda y LTV en su lugar). Se sigue el cuadro tal como está impreso.")),
    ("table-6-over-text-activity", T("Write-offs: the text (p. 12) has the housing and consumer write-offs depend on the most recent activity; Table 6 marks activity "
                                     "for commercial and consumer and unemployment for all three, and housing has its own lag and unemployment only. The table as "
                                     "printed is followed, the own-lag mark printed on the Commercial row of the housing column read as the housing portfolio's own lag.",
                                     "Castigos: el texto (p. 12) hace depender los castigos de vivienda y consumo de la actividad más reciente; el Cuadro 6 marca actividad "
                                     "para comercial y consumo y desempleo para las tres, y vivienda tiene solo su propio rezago y el desempleo. Se sigue el cuadro tal como "
                                     "está impreso, leyendo la marca de rezago propio impresa en la fila Comercial de la columna de vivienda como el rezago propio de vivienda.")),
    ("table-7-over-text-unemployment", T("Loans: the text (p. 13) has housing loans depend on recent unemployment; Table 7 has no unemployment row (housing: activity, the "
                                         "long rate and house prices). The table as printed is followed.",
                                         "Colocaciones: el texto (p. 13) hace depender las colocaciones de vivienda del desempleo reciente; el Cuadro 7 no tiene fila de "
                                         "desempleo (vivienda: actividad, la tasa larga y precios de vivienda). Se sigue el cuadro tal como está impreso.")),
    ("no-ltv-no-terms-of-trade", T("The loan-to-value ratio has no public series (the paper builds it from an index of the average mortgage per operation) and the earlier "
                                   "configuration's terms of trade are not in WP 801's grids: the housing provisions equation has no Ln(LTV) term.",
                                   "La razón deuda a garantía no tiene serie pública (el documento la construye con un índice del crédito hipotecario medio por operación) "
                                   "y los términos de intercambio de la configuración anterior no están en las grillas de WP 801: la ecuación de provisiones de vivienda no "
                                   "tiene término Ln(LTV).")),
    ("quarterly-not-monthly", T("Frequency: WP 801 is monthly from 1997; this block is quarterly, because the scenario paths and the house price index are quarterly, "
                                "and starts in 2002 Q1 (the CMF files start in December 2001). The paper's monthly changes are quarterly changes.",
                                "Frecuencia: WP 801 es mensual desde 1997; este bloque es trimestral, porque las trayectorias del escenario y el índice de precios de "
                                "vivienda son trimestrales, y parte en 2002 T1 (los archivos de la CMF parten en diciembre de 2001). Los cambios mensuales del documento "
                                "son cambios trimestrales.")),
    ("portfolio-accounts-from-2008", T("Sample: the CMF files before 2008 hold the stock of provisions, the provisions expense and the write-offs for the whole loan book "
                                       "only, not by portfolio; the equations are therefore fitted from 2008 Q2 (the first quarter with a change in the stock by "
                                       "portfolio), not from 2002 Q1. The macro series are read from 2002.",
                                       "Muestra: los archivos de la CMF anteriores a 2008 traen el stock de provisiones, el gasto en provisiones y los castigos solo para "
                                       "el total de colocaciones, no por cartera; las ecuaciones se ajustan por tanto desde 2008 T2 (el primer trimestre con variación del "
                                       "stock por cartera), no desde 2002 T1. Las series macro se leen desde 2002.")),
    ("unemployment-from-2010", T("Unemployment: the INE series on the current methodology starts in March 2010 (the older ones are a different survey); an equation with "
                                 "unemployment is fitted from the first full quarter, 2010 Q2.",
                                 "Desempleo: la serie del INE con la metodología vigente parte en marzo de 2010 (las anteriores son otra encuesta); una ecuación con "
                                 "desempleo se ajusta desde el primer trimestre completo, 2010 T2.")),
    ("macro-module-absent", T("No macro module: Table 4 of WP 801 (the dynamics of the macro variables) is not estimated; the scenario supplies the macro paths, as it does "
                              "for the US block.",
                              "Sin módulo macro: el Cuadro 4 de WP 801 (la dinámica de las variables macro) no se estima; el escenario aporta las trayectorias macro, "
                              "como en el bloque de EE. UU.")),
    ("medium-rate-held", T("The medium (consumer) rate is held at its base path: neither the scenario of WP 801 (a short and a long rate shock) nor Table 4 (the medium rate "
                           "depends on its own lag only) moves it.",
                           "La tasa media (de consumo) se mantiene en su trayectoria base: ni el escenario de WP 801 (un choque de tasa corta y uno de larga) ni el "
                           "Cuadro 4 (la tasa media depende solo de su propio rezago) la mueven.")),
    ("housing-prices-held", T("House prices are held at their base path under the stress: the scenario of WP 801 states no house-price shock and no macro module links them "
                              "to activity here.",
                              "Los precios de vivienda se mantienen en su trayectoria base bajo el estrés: el escenario de WP 801 no declara un choque de precios de "
                              "vivienda y aquí ningún módulo macro los liga a la actividad.")),
    ("financial-cross-terms-lagged", T("The other financial variable of a grid (loan growth in the provisions equations, the provisions variable in the loan equations) enters "
                                       "one quarter lagged, so the equations are recursive and OLS equation by equation is consistent; WP 801's grids do not date these terms.",
                                       "La otra variable financiera de una grilla (el crecimiento de colocaciones en las ecuaciones de provisiones, la variable de "
                                       "provisiones en las de colocaciones) entra con un trimestre de rezago, de modo que las ecuaciones son recursivas y MCO ecuación por "
                                       "ecuación es consistente; las grillas de WP 801 no fechan estos términos.")),
    ("provisions-from-stock", T("The provisions variable is the change of the stock of provisions over the loans of the previous quarter-end (Eq. 7 of WP 801 net of write-offs), "
                                "not the reported expense; the reported expense (cumulative within the year, from 2012 by portfolio) is a cross-check.",
                                "La variable de provisiones es la variación del stock de provisiones sobre las colocaciones del cierre trimestral anterior (la Ec. 7 de WP 801 "
                                "neta de castigos), no el gasto reportado; el gasto reportado (acumulado dentro del año, por cartera desde 2012) es una verificación cruzada.")),
]
