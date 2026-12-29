import sqlite3

import pytest

from claude_teacher.data_profile import (
    detect_patterns,
    profile_csv,
    profile_sqlite,
    profile_to_markdown,
)


def _columns(profile):
    return {c.name: c for c in profile.tables[0].columns}


def test_csv_type_inference(tmp_path):
    path = tmp_path / "tipos.csv"
    path.write_text(
        "id,preco,data,ativo,nome\n"
        "1,2.5,2024-01-05,true,Ana\n"
        "2,3.75,2024-02-10,false,Beto\n"
        "3,4,2024-03-15,yes,Caio\n",
        encoding="utf-8",
    )
    profile = profile_csv(path)
    assert profile.kind == "csv"
    table = profile.tables[0]
    assert table.row_count == 3
    cols = _columns(profile)
    assert cols["id"].inferred_type == "integer"
    assert cols["preco"].inferred_type == "float"
    assert cols["data"].inferred_type == "date"
    assert cols["ativo"].inferred_type == "boolean"
    assert cols["nome"].inferred_type == "text"


def test_csv_numeric_min_max_and_date_range(tmp_path):
    path = tmp_path / "minmax.csv"
    path.write_text("n,d\n5,2024-03-01\n-2,2024-01-01\n9,2024-02-01\n", encoding="utf-8")
    cols = _columns(profile_csv(path))
    assert cols["n"].min_value == "-2"
    assert cols["n"].max_value == "9"
    assert cols["d"].min_value.startswith("2024-01-01")
    assert cols["d"].max_value.startswith("2024-03-01")


def test_csv_nulls_and_distinct(tmp_path):
    path = tmp_path / "nulos.csv"
    path.write_text(
        "a,b\n1,x\n,x\nNA,y\n3,\n3,x\n",
        encoding="utf-8",
    )
    profile = profile_csv(path)
    cols = _columns(profile)
    assert cols["a"].null_count == 2  # empty and NA
    assert cols["a"].non_null_count == 3
    assert cols["a"].distinct_count == 2  # "1" and "3"
    assert cols["a"].inferred_type == "integer"
    assert cols["b"].null_count == 1
    assert cols["b"].distinct_count == 2
    assert cols["b"].top_values[0] == ("x", 3)


def test_csv_semicolon_delimiter_and_utf8_bom(tmp_path):
    path = tmp_path / "pt.csv"
    path.write_bytes(
        "\ufeffcidade;populacao;cidade_nome\nSão Paulo;12000;São Paulo\nRio;6000;Rio\n".encode(
            "utf-8"
        )
    )
    profile = profile_csv(path)
    cols = _columns(profile)
    assert list(cols) == ["cidade", "populacao", "cidade_nome"]
    assert cols["populacao"].inferred_type == "integer"
    assert cols["cidade"].top_values[0][0] in ("São Paulo", "Rio")


def test_csv_sample_rows(tmp_path):
    path = tmp_path / "amostra.csv"
    path.write_text("x\n1\n2\n3\n4\n", encoding="utf-8")
    profile = profile_csv(path, sample_rows=2)
    assert profile.tables[0].sample_rows == [["1"], ["2"]]


def test_sqlite_profile_is_read_only(tmp_path):
    db = tmp_path / "dados.db"
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE vendas (id INTEGER, valor REAL, cliente TEXT)")
        conn.executemany(
            "INSERT INTO vendas VALUES (?, ?, ?)",
            [(i, i * 1.5, "ana" if i % 2 else "beto") for i in range(1, 11)],
        )
        conn.commit()

    profile = profile_sqlite(db)
    assert profile.kind == "sqlite"
    table = profile.tables[0]
    assert table.name == "vendas"
    assert table.row_count == 10
    cols = _columns(profile)
    assert cols["id"].inferred_type == "integer"
    assert cols["valor"].inferred_type == "float"
    assert cols["cliente"].distinct_count == 2

    # The database must not accept writes through a read-only connection.
    uri = db.resolve().as_uri() + "?mode=ro"
    ro = sqlite3.connect(uri, uri=True)
    try:
        with pytest.raises(sqlite3.OperationalError):
            ro.execute("INSERT INTO vendas VALUES (99, 1.0, 'x')")
    finally:
        ro.close()

    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM vendas").fetchone()[0] == 10


def test_correlation_finding(tmp_path):
    path = tmp_path / "corr.csv"
    lines = ["x,y,z"]
    zs = [5, 1, 9, 2, 8, 3, 7, 4, 6, 0]
    for i in range(10):
        lines.append(f"{i},{2 * i + 1},{zs[i]}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    profile = profile_csv(path)
    findings = detect_patterns(profile)
    corr = [f for f in findings if "correlacionadas" in f]
    assert len(corr) == 1
    assert "'x'" in corr[0] and "'y'" in corr[0]
    assert "'z'" not in corr[0]


def test_constant_null_heavy_and_monotonic_findings(tmp_path):
    path = tmp_path / "padroes.csv"
    path.write_text(
        "id,fixo,quase_vazio,data\n"
        "1,A,,2024-01-01\n"
        "2,A,,2024-01-02\n"
        "3,A,,2024-01-03\n"
        "4,A,x,2024-01-04\n",
        encoding="utf-8",
    )
    findings = detect_patterns(profile_csv(path))
    text = "\n".join(findings)
    assert "'fixo' é constante" in text
    assert "'quase_vazio' tem 75% de valores nulos" in text
    assert "'id' é estritamente crescente" in text
    assert "'data' é estritamente crescente" in text


def test_cp1252_fallback(tmp_path):
    path = tmp_path / "latin.csv"
    path.write_bytes("nome,cidade\nJosé,São Paulo\n".encode("cp1252"))
    profile = profile_csv(path)
    assert profile.tables[0].sample_rows == [["José", "São Paulo"]]


def test_markdown_contains_title_sections_and_column_names(tmp_path):
    path = tmp_path / "md.csv"
    path.write_text("alpha,beta\n1,2\n2,4\n3,6\n", encoding="utf-8")
    md = profile_to_markdown(profile_csv(path))
    assert md.startswith("# PATTERNS")
    assert "## Padrões" in md
    assert "### Coluna: alpha" in md
    assert "### Coluna: beta" in md
    assert "alpha" in md and "beta" in md
    assert "| Tipo | integer |" in md


def test_markdown_for_sqlite(tmp_path):
    db = tmp_path / "md.db"
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE pessoas (nome TEXT, idade INTEGER)")
        conn.execute("INSERT INTO pessoas VALUES ('Ana', 30)")
        conn.commit()
    md = profile_to_markdown(profile_sqlite(db))
    assert "## Tabela: pessoas" in md
    assert "### Coluna: nome" in md
    assert "### Coluna: idade" in md
