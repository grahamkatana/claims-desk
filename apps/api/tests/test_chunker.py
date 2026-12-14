from claims.slices.ingestion.chunker import chunk_pages


def test_each_chunk_keeps_its_page_number():
    chunks = chunk_pages("pol1", ["Hail damage is covered.", "Flood is excluded."])
    assert [(c.page, c.text) for c in chunks] == [(1, "Hail damage is covered."), (2, "Flood is excluded.")]


def test_chunks_never_cross_a_page():
    long = "word " * 600
    chunks = chunk_pages("pol1", [long, "short page"], max_chars=1000, overlap=100)
    assert {c.page for c in chunks[:-1]} == {1} and chunks[-1].page == 2
    assert all(len(c.text) <= 1000 for c in chunks)


def test_ids_are_stable_and_index_safe():
    a = chunk_pages("Policy Wording v2.pdf", ["x"])[0].id
    assert a == chunk_pages("Policy Wording v2.pdf", ["x"])[0].id
    assert all(ch.isalnum() or ch in "-_=" for ch in a)


def test_blank_pages_are_skipped():
    assert [c.page for c in chunk_pages("p", ["", "  \n ", "text"])] == [3]
