from test_access import tenants, as_user


def test_pagination_preserves_legacy_scopes_and_filters(client, tenants):
    legacy = client.get('/api/procesos').json()
    assert isinstance(legacy, list)
    expected = [r['id'] for r in legacy]
    first = client.get('/api/procesos/pagina?limit=1')
    assert first.status_code == 200 and first.headers['cache-control'] == 'no-store'
    data = first.json()
    assert data['total'] == len(expected) and data['items'][0]['id'] == expected[0]
    second = client.get('/api/procesos/pagina?limit=1&offset=1').json()
    assert second['items'][0]['id'] == expected[1]
    assert client.get('/api/procesos/pagina?offset=99999').json()['has_more'] is False
    assert client.get('/api/procesos/pagina', params={'cuba_id': tenants['foreign']['cube']}).status_code == 404
    assert client.patch('/api/procesos/1/finalizar').status_code == 200
    assert [r['id'] for r in client.get('/api/procesos/pagina?grupo=cerrados').json()['items']] == [1]
    assert 1 not in [r['id'] for r in client.get('/api/procesos/pagina?grupo=activos').json()['items']]
    as_user(client, tenants['stranger'])
    assert [r['id'] for r in client.get('/api/procesos/pagina').json()['items']] == [tenants['foreign']['process']]


def test_invalid_pagination_and_missing_identity(client):
    for query in ('limit=101', 'limit=0', 'offset=-1', 'grupo=invalid', 'cuba_id=0'):
        assert client.get('/api/procesos/pagina?' + query).status_code == 422
    client.headers.pop('Authorization')
    assert client.get('/api/procesos/pagina').status_code == 401


def test_filtros_combinados_intervenciones_y_lote_cerrado(client, tenants):
    from datetime import datetime, timedelta, timezone
    ahora = datetime.now(timezone.utc)
    rango = dict(desde=(ahora - timedelta(days=2)).isoformat(), hasta=(ahora + timedelta(days=1)).isoformat())
    tipos = ["adicion_nutrientes", "inoculacion_levadura", "control_temperatura", "remontaje", "trasiego"]
    body = {"fermentacion_id": 1, "message": "Ensayo documentado", "dosis": "20 L", "author": "Firma ajena"}
    for tipo in tipos:
        assert client.post("/api/bitacora", json={**body, "type": tipo, "dosis": " "}).status_code == 422
        respuesta = client.post("/api/bitacora", json={**body, "type": tipo})
        assert respuesta.status_code == 201, respuesta.text
        assert respuesta.json()["author"] != body["author"]
    assert client.post("/api/bitacora", json={**body, "type": "inventado"}).status_code == 422
    as_user(client, tenants["member"])
    segunda = client.post("/api/bitacora", json={**body, "type": "remontaje", "dosis": "40 L"})
    assert segunda.status_code == 201 and segunda.json()["author"] == "Scoped operator"
    assert client.post("/api/bitacora", json={**body, "type": "remontaje", "fermentacion_id": tenants["second"]["process"]}).status_code == 404
    as_user(client, 1)
    assert client.patch("/api/procesos/1/finalizar").is_success
    filtros = {**rango, "grupo": "cerrados", "estado": "finalizada", "bodega_id": 1, "cuba_id": 1, "cepa_id": 1}
    assert [p["id"] for p in client.get("/api/procesos/pagina", params=filtros).json()["items"]] == [1]
    assert client.get("/api/procesos/pagina", params={**filtros, "bodega_id": tenants["second"]["warehouse"]}).json()["total"] == 0
    consulta = {**rango, "tipo": "remontaje", "fermentacion_id": 1}
    notas = client.get("/api/bitacora", params=consulta).json()
    assert [n["dosis"] for n in notas] == ["40 L", "20 L"]
    assert len({n["author"] for n in notas}) == 2
    for url in ("/api/bitacora", "/api/procesos/pagina"):
        assert client.get(url, params={"desde": rango["hasta"], "hasta": rango["desde"]}).status_code == 422
    as_user(client, tenants["stranger"])
    assert client.get("/api/bitacora", params=consulta).json() == []
