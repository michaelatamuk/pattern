from pattern.application.catalogue_check import verify


def test_catalogue_is_sound(ctx):
    result = verify(ctx)
    assert result["ok"], result["issues"]
    assert result["problems_checked"] == ctx.problems.count()
    assert result["variants_checked"] == ctx.variants.count()


def test_verify_reports_a_broken_reference(ctx):
    ctx.db.execute(
        "UPDATE problem SET reference_solution = ? WHERE id = ?",
        ("def balanced_brackets(text):\n    return True\n", "prob_balanced_brackets"),
    )
    result = verify(ctx)
    assert not result["ok"]
    assert any(issue["kind"] == "reference" for issue in result["issues"])


def test_verify_reports_a_non_discriminative_variant(ctx):
    parent = ctx.problems.get("prob_pair_sum_sorted")
    ctx.db.execute(
        "UPDATE variant SET tests_json = ?, reference_solution = ? WHERE parent_problem_id = ?",
        (
            '{"kind":"function","entry":"pair_sum_sorted","cases":[{"name":"same","args":[[2,7,11,15],9],"expected":[0,1]}]}',
            parent["reference_solution"],
            "prob_pair_sum_sorted",
        ),
    )
    result = verify(ctx)
    assert not result["ok"]
    assert any(issue["kind"] == "not_discriminative" for issue in result["issues"])
