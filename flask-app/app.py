"""Flask-interface voor een OpenLink Virtuoso triplestore.

Biedt een eenvoudige web-UI om SPARQL-queries uit te voeren tegen Virtuoso
en laadt bij het opstarten een kleine voorbeeld-dataset (een mini-kennisgraaf).
"""

import os
import threading
import time

import requests
from requests.auth import HTTPDigestAuth
from flask import Flask, jsonify, render_template, request

# --- Configuratie (overschrijfbaar via environment variables) ---------------
VIRTUOSO_HOST = os.environ.get("VIRTUOSO_HOST", "virtuoso")
VIRTUOSO_PORT = os.environ.get("VIRTUOSO_PORT", "8890")
DBA_USER = os.environ.get("DBA_USER", "dba")
DBA_PASSWORD = os.environ.get("DBA_PASSWORD", "dba")

BASE_URL = f"http://{VIRTUOSO_HOST}:{VIRTUOSO_PORT}"
SPARQL_ENDPOINT = f"{BASE_URL}/sparql"            # publiek, alleen-lezen
SPARQL_AUTH_ENDPOINT = f"{BASE_URL}/sparql-auth"  # vereist DBA-auth, voor updates

DEMO_GRAPH = "http://example.org/demo"

app = Flask(__name__)

# --- Voorbeelddata: een kleine kennisgraaf over personen en boeken ----------
SAMPLE_DATA = f"""
PREFIX ex:   <http://example.org/>
PREFIX foaf: <http://xmlns.com/foaf/0.1/>
PREFIX dc:   <http://purl.org/dc/terms/>

INSERT DATA {{
  GRAPH <{DEMO_GRAPH}> {{
    ex:alice  a foaf:Person ; foaf:name "Alice Jansen" ;  foaf:age 30 ;
              foaf:knows ex:bob, ex:carol .
    ex:bob    a foaf:Person ; foaf:name "Bob de Vries" ;  foaf:age 42 ;
              foaf:knows ex:alice .
    ex:carol  a foaf:Person ; foaf:name "Carol Smit" ;    foaf:age 27 ;
              foaf:knows ex:alice ; ex:authored ex:book1 .
    ex:dave   a foaf:Person ; foaf:name "Dave Bakker" ;   foaf:age 35 ;
              ex:authored ex:book2 .

    ex:book1  a ex:Book ; dc:title "Het Semantische Web" ;
              dc:creator ex:carol ; ex:year 2021 .
    ex:book2  a ex:Book ; dc:title "Graafdatabases in de Praktijk" ;
              dc:creator ex:dave ; ex:year 2023 .
  }}
}}
"""

DEFAULT_QUERY = """PREFIX foaf: <http://xmlns.com/foaf/0.1/>
PREFIX ex:   <http://example.org/>

SELECT ?naam ?leeftijd
FROM <http://example.org/demo>
WHERE {
  ?persoon a foaf:Person ;
           foaf:name ?naam ;
           foaf:age  ?leeftijd .
}
ORDER BY DESC(?leeftijd)"""


def run_select(query: str) -> dict:
    """Voer een SPARQL SELECT/ASK/CONSTRUCT uit en geef JSON-resultaten terug."""
    resp = requests.post(
        SPARQL_ENDPOINT,
        data={"query": query, "format": "application/sparql-results+json"},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()


def run_update(query: str) -> str:
    """Voer een SPARQL UPDATE (INSERT/DELETE) uit via de geauthenticeerde endpoint."""
    resp = requests.post(
        SPARQL_AUTH_ENDPOINT,
        data={"query": query},
        auth=HTTPDigestAuth(DBA_USER, DBA_PASSWORD),
        timeout=30,
    )
    resp.raise_for_status()
    return resp.text


def wait_for_virtuoso(timeout: int = 180) -> bool:
    """Wacht tot de SPARQL-endpoint van Virtuoso reageert."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            requests.get(SPARQL_ENDPOINT, params={"query": "ASK {}"}, timeout=5)
            return True
        except requests.RequestException:
            time.sleep(3)
    return False


def bootstrap_sample_data() -> None:
    """Wacht op Virtuoso en laad (idempotent) de voorbeelddata in de demo-graaf."""
    if not wait_for_virtuoso():
        app.logger.warning("Virtuoso niet bereikbaar binnen timeout; data niet geladen.")
        return
    try:
        run_update(f"DROP SILENT GRAPH <{DEMO_GRAPH}>")
        run_update(SAMPLE_DATA)
        app.logger.info("Voorbeelddata geladen in graaf %s", DEMO_GRAPH)
    except requests.RequestException as exc:
        app.logger.warning("Kon voorbeelddata niet laden: %s", exc)


# --- Routes -----------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html", default_query=DEFAULT_QUERY)


@app.route("/api/query", methods=["POST"])
def api_query():
    query = (request.json or {}).get("query", "").strip()
    if not query:
        return jsonify({"error": "Lege query."}), 400
    try:
        return jsonify(run_select(query))
    except requests.HTTPError as exc:
        body = exc.response.text if exc.response is not None else str(exc)
        return jsonify({"error": body}), 400
    except requests.RequestException as exc:
        return jsonify({"error": f"Verbinding met Virtuoso mislukt: {exc}"}), 502


@app.route("/api/reload", methods=["POST"])
def api_reload():
    try:
        run_update(f"DROP SILENT GRAPH <{DEMO_GRAPH}>")
        run_update(SAMPLE_DATA)
        return jsonify({"status": "ok", "message": "Voorbeelddata opnieuw geladen."})
    except requests.RequestException as exc:
        return jsonify({"error": str(exc)}), 502


@app.route("/health")
def health():
    try:
        requests.get(SPARQL_ENDPOINT, params={"query": "ASK {}"}, timeout=5)
        return jsonify({"status": "ok", "virtuoso": BASE_URL})
    except requests.RequestException as exc:
        return jsonify({"status": "down", "error": str(exc)}), 503


# Laad voorbeelddata op de achtergrond zodat de webserver direct beschikbaar is.
threading.Thread(target=bootstrap_sample_data, daemon=True).start()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
