"""Configuracao central do app."""
import os

APP_NAME = "BioEduca"
APP_VERSION = "2.0.0"

# Somente HTTPS: a Play Store e o Android modernos bloqueiam trafego em texto puro.
API_BASE_URL = os.environ.get("BIOEDUCA_API_URL", "https://lcad.deinfo.uepg.br/bioeduca").rstrip("/")
if not API_BASE_URL.startswith("https://") and os.environ.get("BIOEDUCA_ALLOW_HTTP") != "1":
    raise RuntimeError("API_BASE_URL precisa usar HTTPS.")

# Copia das fotos das plantas (o bucket original do Google esta bloqueado). Estrutura:
# <IMAGE_BASE_URL>/<id_da_planta>/<slug>.jpg  (gerada por tools/build_images.py).
# Para usar outro servidor (ex.: LCAD), defina BIOEDUCA_IMAGE_URL; vazio desliga a troca.
IMAGE_BASE_URL = os.environ.get(
    "BIOEDUCA_IMAGE_URL", "https://fabiofagundes01.github.io/Bioeducap-Python/plants"
).rstrip("/")

REQUEST_TIMEOUT = 30.0
PAGE_SIZE = 10

# URL publica da politica de privacidade (exigida pela Play Console).
# Publicada via GitHub Pages (pasta docs/ do repositorio).
PRIVACY_POLICY_URL = "https://fabiofagundes01.github.io/Bioeducap-Python/privacy-policy/"

# Paleta (identica ao app original).
PRIMARY = "#539229"
LIGHT_GRAY = "#a5a8a5"
DARK_BG = "#292929"
LIGHT_BG = "#ffffff"
