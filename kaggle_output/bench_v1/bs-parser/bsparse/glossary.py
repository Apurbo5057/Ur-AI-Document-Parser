"""Unofficial JA -> EN labels for common JP-GAAP balance-sheet items.

For readability only (the author does not read Japanese). The official source is
the English label linkbase of the EDINET taxonomy; replace this dict with it
when the XBRL step is added. Labels are matched after NFKC + whitespace removal,
so （純額） and (純額) both match.
"""
from __future__ import annotations

import re

from .normalize import squeeze

_BASE = {
    # sections and totals
    "資産の部": "Assets", "負債の部": "Liabilities", "純資産の部": "Net assets",
    "流動資産": "Current assets", "固定資産": "Non-current assets",
    "有形固定資産": "Property, plant and equipment", "無形固定資産": "Intangible assets",
    "投資その他の資産": "Investments and other assets",
    "流動負債": "Current liabilities", "固定負債": "Non-current liabilities",
    "株主資本": "Shareholders' equity",
    "その他の包括利益累計額": "Accumulated other comprehensive income",
    "資産合計": "Total assets", "負債合計": "Total liabilities", "純資産合計": "Total net assets",
    "負債純資産合計": "Total liabilities and net assets",
    # current assets
    "現金及び預金": "Cash and deposits", "受取手形": "Notes receivable - trade",
    "売掛金": "Accounts receivable - trade",
    "受取手形及び売掛金": "Notes and accounts receivable - trade",
    "電子記録債権": "Electronically recorded monetary claims - operating",
    "契約資産": "Contract assets", "有価証券": "Securities",
    "商品及び製品": "Merchandise and finished goods", "仕掛品": "Work in process",
    "原材料及び貯蔵品": "Raw materials and supplies", "前払費用": "Prepaid expenses",
    "短期貸付金": "Short-term loans receivable", "未収入金": "Accounts receivable - other",
    "貸倒引当金": "Allowance for doubtful accounts", "その他": "Other",
    # non-current assets
    "建物及び構築物": "Buildings and structures",
    "機械装置及び運搬具": "Machinery, equipment and vehicles",
    "工具、器具及び備品": "Tools, furniture and fixtures", "土地": "Land",
    "リース資産": "Leased assets", "建設仮勘定": "Construction in progress",
    "減価償却累計額": "Accumulated depreciation",
    "減損損失累計額": "Accumulated impairment loss",
    "のれん": "Goodwill", "ソフトウエア": "Software", "ソフトウェア": "Software",
    "投資有価証券": "Investment securities",
    "関係会社株式": "Shares of subsidiaries and associates",
    "長期貸付金": "Long-term loans receivable",
    "退職給付に係る資産": "Retirement benefit asset",
    "繰延税金資産": "Deferred tax assets", "差入保証金": "Guarantee deposits",
    # liabilities and net assets (for the next page)
    "支払手形及び買掛金": "Notes and accounts payable - trade", "買掛金": "Accounts payable - trade",
    "電子記録債務": "Electronically recorded obligations - operating",
    "短期借入金": "Short-term borrowings",
    "1年内返済予定の長期借入金": "Current portion of long-term borrowings",
    "リース債務": "Lease liabilities", "未払金": "Accounts payable - other",
    "未払法人税等": "Income taxes payable", "賞与引当金": "Provision for bonuses",
    "長期借入金": "Long-term borrowings",
    "退職給付に係る負債": "Retirement benefit liability",
    "繰延税金負債": "Deferred tax liabilities", "資産除去債務": "Asset retirement obligations",
    "資本金": "Share capital", "資本剰余金": "Capital surplus", "利益剰余金": "Retained earnings",
    "自己株式": "Treasury shares",
    "その他有価証券評価差額金": "Valuation difference on available-for-sale securities",
    "為替換算調整勘定": "Foreign currency translation adjustment",
    "退職給付に係る調整累計額": "Remeasurements of defined benefit plans",
    "非支配株主持分": "Non-controlling interests",
}
GLOSSARY = {squeeze(k): v for k, v in _BASE.items()}


def label_en(label: str) -> str | None:
    key = squeeze(label)
    if key in GLOSSARY:
        return GLOSSARY[key]
    m = re.fullmatch(r"(.+)\(純額\)", key)  # "X（純額）" -> "X, net"
    if m and m[1] in GLOSSARY:
        return GLOSSARY[m[1]] + ", net"
    m = re.fullmatch(r"(.+)合計", key)  # "X合計" -> "Total X"
    if m and m[1] in GLOSSARY:
        base = GLOSSARY[m[1]]
        return "Total " + base[0].lower() + base[1:]
    return None
