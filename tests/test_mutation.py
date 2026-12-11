from coordinator.mutation import MUTATIONS, run


def test_the_verifier_refuses_every_applied_mutation_and_passes_every_clean_note():
    r = run()
    assert r["clean_notes_passing"] == r["clean_notes"]
    assert r["applied"] >= 150
    assert r["misses"] == [], r["misses"][:5]
    assert r["caught"] == r["applied"]
    assert all(v["applied"] > 0 for v in r["mutations"].values()), {k: v for k, v in r["mutations"].items() if not v["applied"]}
    assert set(r["mutations"]) == set(MUTATIONS)
