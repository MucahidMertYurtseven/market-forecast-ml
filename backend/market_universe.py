"""Static BIST100 universe used by ingestion, validation and the dashboard.

The constituent list is intentionally a code-level allowlist. Borsa Istanbul
reviews BIST100 membership quarterly, so update ``BIST100_AS_OF`` together with
the tuple below when a new index period starts.
"""

from dataclasses import dataclass

from errors import ValidationError

# Latest available KAP / Borsa Istanbul constituent compilation used for this
# project. Review after each quarterly index rebalance.
BIST100_AS_OF = "2026-12-04"


@dataclass(frozen=True)
class AssetSpec:
    symbol: str
    name: str
    asset_type: str = "stock"


BIST100_INDEX = AssetSpec("XU100.IS", "BIST 100 Index", "index")


BIST100_STOCKS: tuple[AssetSpec, ...] = (
    AssetSpec("AEFES.IS", "Anadolu Efes"),
    AssetSpec("AGHOL.IS", "Anadolu Group Holding"),
    AssetSpec("AHGAZ.IS", "Ahlatci Dogalgaz"),
    AssetSpec("AKBNK.IS", "Akbank"),
    AssetSpec("AKCNS.IS", "Akcansa"),
    AssetSpec("AKFYE.IS", "Akfen Renewable Energy"),
    AssetSpec("AKSA.IS", "Aksa Akrilik"),
    AssetSpec("AKSEN.IS", "Aksa Energy"),
    AssetSpec("ALARK.IS", "Alarko Holding"),
    AssetSpec("ALBRK.IS", "Albaraka Turk"),
    AssetSpec("ALTNY.IS", "Altinay Defense"),
    AssetSpec("ANHYT.IS", "Anadolu Hayat Emeklilik"),
    AssetSpec("ANSGR.IS", "Anadolu Sigorta"),
    AssetSpec("ARCLK.IS", "Arcelik"),
    AssetSpec("ASELS.IS", "Aselsan"),
    AssetSpec("ASTOR.IS", "Astor Energy"),
    AssetSpec("AYGAZ.IS", "Aygaz"),
    AssetSpec("BERA.IS", "Bera Holding"),
    AssetSpec("BIMAS.IS", "BIM"),
    AssetSpec("BINHO.IS", "1000 Yatirimlar Holding"),
    AssetSpec("BRSAN.IS", "Borusan Boru"),
    AssetSpec("BRYAT.IS", "Borusan Yatirim"),
    AssetSpec("BTCIM.IS", "Baticim"),
    AssetSpec("CANTE.IS", "Can2 Termik"),
    AssetSpec("CCOLA.IS", "Coca-Cola Icecek"),
    AssetSpec("CIMSA.IS", "Cimsa"),
    AssetSpec("CVKMD.IS", "CVK Maden"),
    AssetSpec("CWENE.IS", "CW Energy"),
    AssetSpec("DOAS.IS", "Dogus Otomotiv"),
    AssetSpec("DOHOL.IS", "Dogan Holding"),
    AssetSpec("ECILC.IS", "Eis Eczacibasi Ilac"),
    AssetSpec("ECZYT.IS", "Eczacibasi Yatirim"),
    AssetSpec("EGEEN.IS", "Ege Endustri"),
    AssetSpec("EGGUB.IS", "Ege Gubre"),
    AssetSpec("EKGYO.IS", "Emlak Konut GYO"),
    AssetSpec("ENERY.IS", "Enerya Energy"),
    AssetSpec("ENJSA.IS", "Enerjisa Energy"),
    AssetSpec("ENKAI.IS", "Enka Insaat"),
    AssetSpec("ENTRA.IS", "IC Enterra Energy"),
    AssetSpec("EREGL.IS", "Erdemir"),
    AssetSpec("EUREN.IS", "Europen Endustri"),
    AssetSpec("FENER.IS", "Fenerbahce Futbol"),
    AssetSpec("FROTO.IS", "Ford Otosan"),
    AssetSpec("GARAN.IS", "Garanti BBVA"),
    AssetSpec("GLRMK.IS", "Gulermak"),
    AssetSpec("GLYHO.IS", "Global Yatirim Holding"),
    AssetSpec("GRSEL.IS", "Gur-Sel Turizm"),
    AssetSpec("GUBRF.IS", "Gubre Fabrikalari"),
    AssetSpec("GWIND.IS", "Galata Wind Energy"),
    AssetSpec("HALKB.IS", "Halkbank"),
    AssetSpec("HEKTS.IS", "Hektas"),
    AssetSpec("ISCTR.IS", "Is Bankasi"),
    AssetSpec("ISDMR.IS", "Iskenderun Demir Celik"),
    AssetSpec("ISMEN.IS", "Is Yatirim"),
    AssetSpec("KARSN.IS", "Karsan Otomotiv"),
    AssetSpec("KATMR.IS", "Katmerciler"),
    AssetSpec("KCAER.IS", "Kocaer Celik"),
    AssetSpec("KCHOL.IS", "Koc Holding"),
    AssetSpec("KORDS.IS", "Kordsa"),
    AssetSpec("KRDMD.IS", "Kardemir (D)"),
    AssetSpec("LMKDC.IS", "Limak Dogu Anadolu Cimento"),
    AssetSpec("MAVI.IS", "Mavi Giyim"),
    AssetSpec("MGROS.IS", "Migros"),
    AssetSpec("MPARK.IS", "MLP Saglik"),
    AssetSpec("OBAMS.IS", "Oba Makarnacilik"),
    AssetSpec("ODAS.IS", "Odas Elektrik"),
    AssetSpec("OTKAR.IS", "Otokar"),
    AssetSpec("OYAKC.IS", "Oyak Cimento"),
    AssetSpec("PAHOL.IS", "Pasifik Holding"),
    AssetSpec("PETKM.IS", "Petkim"),
    AssetSpec("PGSUS.IS", "Pegasus"),
    AssetSpec("RGYAS.IS", "Ronesans Gayrimenkul"),
    AssetSpec("RYSAS.IS", "Reysas Lojistik"),
    AssetSpec("SAHOL.IS", "Sabanci Holding"),
    AssetSpec("SASA.IS", "Sasa Polyester"),
    AssetSpec("SISE.IS", "Sise Cam"),
    AssetSpec("SNGYO.IS", "Sinpas GYO"),
    AssetSpec("SOKM.IS", "Sok Marketler"),
    AssetSpec("TABGD.IS", "TAB Gida"),
    AssetSpec("TAVHL.IS", "TAV Airports"),
    AssetSpec("TCELL.IS", "Turkcell"),
    AssetSpec("TCKRC.IS", "Kirac Galvaniz"),
    AssetSpec("THYAO.IS", "Turkish Airlines"),
    AssetSpec("TKFEN.IS", "Tekfen Holding"),
    AssetSpec("TOASO.IS", "Tofas"),
    AssetSpec("TRALT.IS", "Turk Altin Isletmeleri"),
    AssetSpec("TRENJ.IS", "TR Dogal Enerji"),
    AssetSpec("TRGYO.IS", "Torunlar GYO"),
    AssetSpec("TRMET.IS", "TR Anadolu Metal"),
    AssetSpec("TSKB.IS", "TSKB"),
    AssetSpec("TTKOM.IS", "Turk Telekom"),
    AssetSpec("TTRAK.IS", "Turk Traktor"),
    AssetSpec("TUKAS.IS", "Tukas"),
    AssetSpec("TUPRS.IS", "Tupras"),
    AssetSpec("TURSG.IS", "Turkiye Sigorta"),
    AssetSpec("ULKER.IS", "Ulker"),
    AssetSpec("VAKBN.IS", "VakifBank"),
    AssetSpec("VESTL.IS", "Vestel"),
    AssetSpec("YKBNK.IS", "Yapi Kredi"),
    AssetSpec("ZOREN.IS", "Zorlu Energy"),
)

BIST100_ASSETS: tuple[AssetSpec, ...] = (BIST100_INDEX, *BIST100_STOCKS)
BIST100_SYMBOLS: tuple[str, ...] = tuple(asset.symbol for asset in BIST100_ASSETS)
BIST100_SYMBOL_SET = frozenset(BIST100_SYMBOLS)

# High-weight, high-liquidity names shown in the dashboard quick-pick bar.
# XU100.IS stays first so the index is always one click away.
BIST100_QUICK_PICKS: tuple[str, ...] = (
    "XU100.IS",
    "ASELS.IS",
    "TUPRS.IS",
    "BIMAS.IS",
    "THYAO.IS",
    "AKBNK.IS",
    "KCHOL.IS",
    "YKBNK.IS",
    "EREGL.IS",
)
BIST100_QUICK_PICK_SET = frozenset(BIST100_QUICK_PICKS)

_QUICK_PICK_ORDER = {symbol: index for index, symbol in enumerate(BIST100_QUICK_PICKS)}
_REMAINING_ORDER = sorted(BIST100_SYMBOL_SET - BIST100_QUICK_PICK_SET)
BIST100_ORDER: dict[str, int] = {
    symbol: index
    for index, symbol in enumerate(
        list(BIST100_QUICK_PICKS) + _REMAINING_ORDER
    )
}

_ASSET_BY_SYMBOL = {asset.symbol: asset for asset in BIST100_ASSETS}


def get_asset_spec(symbol: str) -> AssetSpec | None:
    """Return the BIST100 metadata for a symbol, if it is in the universe."""
    if not isinstance(symbol, str):
        return None
    return _ASSET_BY_SYMBOL.get(symbol.strip().upper())


def validate_bist100_symbol(symbol: str) -> str:
    """Normalize and validate a symbol against the current BIST100 allowlist."""
    normalized = symbol.strip().upper() if isinstance(symbol, str) else ""
    if normalized not in BIST100_SYMBOL_SET:
        raise ValidationError(
            "symbol must be one of the current BIST100 constituents or XU100.IS. "
            "Use GET /api/universe to inspect the supported list."
        )
    return normalized
