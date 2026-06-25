# Virtuoso + Flask demo

Een minimale, werkende demo met twee containers:

| Container | Image | Poort | Rol |
|-----------|-------|-------|-----|
| `virtuoso` | `openlink/virtuoso-opensource-7` | `8890`, `1111` | RDF/SPARQL triplestore |
| `web` | Flask (eigen image) | `5000` | Web-interface vóór Virtuoso |

De Flask-app laadt bij het opstarten automatisch een kleine voorbeeld-kennisgraaf
(personen + boeken) in de graaf `http://example.org/demo` en biedt een UI om
SPARQL-queries uit te voeren.

## Starten

```bash
docker compose up --build
```

Wacht tot Virtuoso "healthy" is (eerste keer ~20–40 s). Open daarna:

- **Web-UI:**            http://localhost:5001
- **Virtuoso SPARQL:**   http://localhost:8890/sparql
- **Virtuoso Conductor:** http://localhost:8890/conductor  (login: `dba` / `dba`)

Stoppen: `Ctrl+C`, daarna `docker compose down` (of `down -v` om ook de data te wissen).

## Gebruik

1. Open http://localhost:5001
2. De voorbeeldquery staat al klaar — klik **▶ Uitvoeren**.
3. Gebruik de knoppen (Personen / Boeken / Wie kent wie / Alle triples) voor
   meer voorbeelden, of typ je eigen SPARQL.
4. **↻ Voorbeelddata herladen** zet de demo-graaf terug naar de begintoestand.

### Voorbeeldquery

```sparql
PREFIX foaf: <http://xmlns.com/foaf/0.1/>
SELECT ?naam ?leeftijd
FROM <http://example.org/demo>
WHERE {
  ?p a foaf:Person ; foaf:name ?naam ; foaf:age ?leeftijd .
}
ORDER BY DESC(?leeftijd)
```

## Architectuur

```
browser ──HTTP──▶ Flask (web:5000) ──SPARQL/HTTP──▶ Virtuoso (virtuoso:8890)
```

- **Lezen** (`SELECT`/`ASK`/`CONSTRUCT`): Flask POST naar de publieke endpoint
  `http://virtuoso:8890/sparql`.
- **Schrijven** (`INSERT`/`DELETE`): via de geauthenticeerde endpoint
  `http://virtuoso:8890/sparql-auth` met DBA digest-auth.

## Projectstructuur

```
.
├── docker-compose.yml          # orkestreert beide containers
└── flask-app/
    ├── Dockerfile
    ├── requirements.txt
    ├── app.py                  # Flask-server + SPARQL-logica
    └── templates/index.html    # web-UI
```

## Configuratie

De Flask-container leest deze environment variables (zie `docker-compose.yml`):

| Variabele | Default | Betekenis |
|-----------|---------|-----------|
| `VIRTUOSO_HOST` | `virtuoso` | hostname van de triplestore |
| `VIRTUOSO_PORT` | `8890` | HTTP-poort van Virtuoso |
| `DBA_USER` / `DBA_PASSWORD` | `dba` / `dba` | DBA-credentials voor updates |

> ⚠️ Dit is een **demo** met standaard `dba/dba`-credentials en een publiek
> beschrijfbare endpoint. Niet zo gebruiken in productie.
