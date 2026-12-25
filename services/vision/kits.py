"""Palettes indicatives à vérifier contre les tenues du match, sans images ni identité."""

# Pays, nom pour la console, dominante et détail distinctif visibles sur le buste.
# Ne pas déduire la langue ou la nationalité d'un visiteur de ces couleurs.
KITS = {
    "ZA": ("Afrique du Sud", "#F6C91B", "#006744"),
    "DZ": ("Algérie", "#FFFFFF", "#007B50"),
    "DE": ("Allemagne", "#FFFFFF", "#202020"),
    "ENG": ("Angleterre", "#FFFFFF", "#163467"),
    "SA": ("Arabie saoudite", "#087848", "#FFFFFF"),
    "AR": ("Argentine", "#75BCE8", "#FFFFFF"),
    "AU": ("Australie", "#FFCC14", "#007451"),
    "BE": ("Belgique", "#C81737", "#171717"),
    "BR": ("Brésil", "#F7D530", "#008855"),
    "CM": ("Cameroun", "#007A44", "#FFCA19"),
    "CA": ("Canada", "#D61F38", "#FFFFFF"),
    "CO": ("Colombie", "#FFD02D", "#133875"),
    "KR": ("Corée du Sud", "#F42447", "#192241"),
    "CI": ("Côte d’Ivoire", "#F67818", "#FFFFFF"),
    "HR": ("Croatie", "#DC2035", "#FFFFFF"),
    "EG": ("Égypte", "#CA1E31", "#191919"),
    "ES": ("Espagne", "#C61D32", "#F8C62D"),
    "US": ("États-Unis", "#FFFFFF", "#182F69"),
    "FR": ("France", "#1641AD", "#FFFFFF"),
    "GH": ("Ghana", "#FFFFFF", "#191919"),
    "IT": ("Italie", "#145AC5", "#FFFFFF"),
    "JP": ("Japon", "#1943AC", "#FFFFFF"),
    "MA": ("Maroc", "#C1272D", "#006241"),
    "MX": ("Mexique", "#006846", "#FFFFFF"),
    "NG": ("Nigeria", "#159457", "#FFFFFF"),
    "NL": ("Pays-Bas", "#F97519", "#172B52"),
    "PT": ("Portugal", "#C31C34", "#006745"),
    "SN": ("Sénégal", "#FFFFFF", "#087745"),
    "CH": ("Suisse", "#DA2138", "#FFFFFF"),
    "TN": ("Tunisie", "#FFFFFF", "#CE1834"),
    "TR": ("Turquie", "#D7172D", "#FFFFFF"),
    "UY": ("Uruguay", "#70B9E3", "#161616"),
}


def colours(pair):
    """Seules deux références connues et distinctes peuvent être comparées."""
    if not isinstance(pair, str):
        raise ValueError("Paire manquante")
    a, sep, b = pair.partition(",")
    if not sep or a == b or a not in KITS or b not in KITS:
        raise ValueError("Palettes incorrectes")
    return dict(jersey=True, team_color=KITS[a][1], team_accent=KITS[a][2],
                opponent_color=KITS[b][1], opponent_accent=KITS[b][2])
