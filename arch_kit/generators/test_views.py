import unittest
from types import SimpleNamespace

from arch_kit.generators import catalogue, model, views, viewtext


class ParseCapabilityTests(unittest.TestCase):
    CTX = views.Ctx([], {}, capabilities={"A6": "Six", "A7": "Seven", "A9": "Data-Centric Security"},
                    cap_prefix="dcra")

    def parse(self, text):
        return views.parse_capability(self.CTX, text)

    def test_one_id(self):
        self.assertEqual(self.parse("dcra:A9"), [("known", "A9")])

    def test_two_ids(self):
        self.assertEqual(self.parse("dcra:A6, dcra:A7"), [("known", "A6"), ("known", "A7")])

    def test_backticks_are_dropped(self):
        self.assertEqual(self.parse("`dcra:A9`"), [("known", "A9")])

    def test_none(self):
        self.assertEqual(self.parse("none"), [("none", "")])

    def test_not_written(self):
        self.assertEqual(self.parse(None), [("not written", "")])

    def test_an_unknown_id(self):
        self.assertEqual(self.parse("dcra:A99"), [("unknown", "dcra:A99")])

    def test_a_word(self):
        self.assertEqual(self.parse("foo"), [("unknown", "foo")])

    def test_the_label(self):
        self.assertEqual(views.capability_label(self.CTX, "A9"), "A9 Data-Centric Security")

    def test_a_count_of_one_is_singular(self):
        self.assertEqual([views.counted(n, "role") for n in (1, 2)], ["1 role", "2 roles"])
        self.assertEqual(views.counted(1, "capability"), "1 capability")
        self.assertEqual(views.counted(3, "capability"), "3 capabilities")


class ProtectionSentenceTests(unittest.TestCase):
    def test_stated_protection_is_counted_apart_and_only_when_present(self):
        P = model.Protection
        end = SimpleNamespace(key=("rec", "m", "CO-B"))

        def edge(entry):
            return SimpleNamespace(end=end, rows=[SimpleNamespace(protected=[entry])])
        both = [edge(P("stated", None, "a gate as written")), edge(P("none", None, "x"))]
        self.assertEqual(views.connection_protection_sentence(both),
                         "Protected by: 2 connections are points of use: 0 enforced by another component, 0 by the "
                         "target itself, 1 with a written none, 1 stated, not classified, 0 not written.")
        self.assertNotIn("stated", views.connection_protection_sentence(both[1:]))


class RegistryTests(unittest.TestCase):
    def test_every_catalogue_generator_is_registered(self):
        for name in catalogue.GENERATORS:
            self.assertIn(name, views.GENERATORS)

    def test_every_feeding_view_of_the_packaged_catalogue_has_a_generator(self):
        for v in catalogue.load()["views"]:
            if v["status"] == "feeds":
                self.assertIn(v["generator"], views.GENERATORS)


class ViewTextTests(unittest.TestCase):
    def test_view_name(self):
        self.assertEqual(viewtext.view_name("Information: Dictionary"), "Information-Dictionary")

    def test_sources_line_groups_paths_by_member(self):
        m = SimpleNamespace(name="m")
        r1, r2 = SimpleNamespace(path="a.md"), SimpleNamespace(path="b.md")
        self.assertEqual(viewtext.sources_line([(m, r1), (m, r2)]), "Sources: m (`a.md`, `b.md`).")

    def test_exceptions_lists_unsolid_claims_and_says_none_otherwise(self):
        rec = model.Record("m", "a.md", "a.md", "components", "T", "CO-A",
                           claims=[("H", 1, "`built`", ["ok"]), ("H", 2, "`proposed`", ["later"])])
        ctx = views.Ctx([], {}, used=[(SimpleNamespace(name="m"), rec)])
        out = viewtext.exceptions(ctx)
        self.assertIn("| m:CO-A | later | proposed |", out)
        self.assertNotIn("| ok |", out)
        self.assertIn("| none |  |  |", viewtext.exceptions(views.Ctx([], {})))

    def test_ordered_views_follow_the_groups(self):
        cw = {"groups": [{"key": "g2", "title": "Two"}, {"key": "g1", "title": "One"}],
              "views": [{"key": "a", "group": "g1"}, {"key": "b", "group": "g2"}, {"key": "c", "group": "g1"}]}
        self.assertEqual([v["key"] for v in viewtext.ordered_views(cw)], ["b", "a", "c"])

    def test_profile_entry_names_the_missing_targets(self):
        e = viewtext.profile_entry({"key": "K", "title": "A B"})
        self.assertEqual(e["file"], "views/K.md")
        self.assertEqual(set(e["no_target"]), {"dodaf202", "naf4"})
        e = viewtext.profile_entry({"key": "K", "title": "A B", "uaf": "U", "dodaf": ["X"],
                                    "naf": {"read": True, "id": "N"}})
        self.assertEqual((e["file"], e["exports"]), ("views/U.md", {"dodaf202": ["X"], "naf4": ["N"]}))
        self.assertNotIn("no_target", e)


def grants_ctx(kind="components", heading="Security roles", header=None, rows=None):
    header = header or ["#", "role", "granted to", "grants", "granted by", "status", "evidence"]
    rows = rows if rows is not None else [
        ["1", "operator", "group:readers", "read", "policy", "built", "a.md"],
        ["2", "Operator", "svc:reporter", "write", "policy", "`built`", ""],
        ["3", "auditor", "group:readers", "list", "policy", "", ""]]
    rec = model.Record("m", "m/g.md", "g.md", kind, "Grants", None,
                       tables=[model.Table(heading, "", header, rows)])
    return views.Ctx([SimpleNamespace(name="m", records=[rec])], {"m": {}}), rec


def render(ctx):
    return views.GENERATORS["security-structure"](ctx, None)


CORR = ["#", "element", "what corresponds", "how closely", "status"]


class SecurityGrantsTests(unittest.TestCase):
    def test_a_grants_table_renders_as_grants(self):
        ctx, _ = grants_ctx()
        out = render(ctx)
        self.assertIn("### Grants (m)", out)
        self.assertIn("3 grants to 2 roles; status: 2 built, 1 not given.", out)
        self.assertIn("| Id | Role | Granted to | Grants | Granted by | Status | Evidence |", out)
        self.assertNotIn("Gaps", out)
        self.assertNotIn("How closely", out)

    def test_the_sentence_counts_distinct_roles_and_statuses(self):
        ctx, _ = grants_ctx()
        self.assertIn("\n3 grants to 2 roles; status: 2 built, 1 not given.\n", render(ctx))

    def test_a_blank_status_reads_not_given(self):
        ctx, _ = grants_ctx()
        self.assertIn("| 3 | auditor | group:readers | list | policy | not given |  |", render(ctx))

    def test_a_six_column_table_has_an_empty_evidence_cell(self):
        ctx, _ = grants_ctx(header=["#", "role", "granted to", "grants", "granted by", "status"],
                            rows=[["1", "operator", "group:readers", "read", "policy", "built"]])
        out = render(ctx)
        self.assertIn("| Evidence |", out)
        self.assertIn("| 1 | operator | group:readers | read | policy | built |  |", out)

    def test_other_tables_give_nothing(self):
        ctx, _ = grants_ctx(heading="Access")
        self.assertEqual(render(ctx), "")
        ctx, _ = grants_ctx(header=["#", "role", "given to", "grants", "granted by", "status"])
        self.assertEqual(render(ctx), "")

    def test_a_correspondence_section_is_unchanged_by_a_grants_record(self):
        corr = model.Record("m", "m/c.md", "c.md", "alignment", "Roles", None, tables=[model.Table(
            "Security roles", "", CORR, [["1", "operator", "reader", "close", "built", ""]])])
        member = SimpleNamespace(name="m", records=[corr])
        before = render(views.Ctx([member], {"m": {}}))
        self.assertIn("#### Gaps", before)
        _, grants = grants_ctx()
        member.records.append(grants)
        after = render(views.Ctx([member], {"m": {}}))
        self.assertTrue(after.startswith(before))
        self.assertGreater(len(after), len(before))

    def test_the_grants_record_is_used(self):
        ctx, rec = grants_ctx()
        render(ctx)
        self.assertTrue(any(r is rec for _m, r in ctx.used))

    def test_a_table_with_no_rows_says_so(self):
        ctx, _rec = grants_ctx(rows=[])
        out = render(ctx)
        self.assertIn("No grants are written.", out)
        self.assertNotIn("status: .", out)


SVC_HEADER = ["#", "service", "provided by", "operations", "status", "evidence"]


def services_rec(rel="s.md", kind="components", heading="Services", header=None, rows=None, title="Services"):
    header = header or SVC_HEADER
    rows = rows if rows is not None else [
        ["1", "search:find", "ReaderApi", "find, list", "built", "a.md"],
        ["2", "search:index", "readerapi", "index", "`built`", ""],
        ["3", "report:run", "reporter", "run", "", ""]]
    return model.Record("m", "m/" + rel, rel, kind, title, None,
                        tables=[model.Table(heading, "", header, rows)])


def services_ctx(**kw):
    rec = services_rec(**kw)
    return views.Ctx([SimpleNamespace(name="m", records=[rec])], {"m": {}}), rec


def render_services(ctx):
    return views.GENERATORS["services"](ctx, None)


class ServicesFormTests(unittest.TestCase):
    def test_a_services_table_renders_as_services(self):
        ctx, _ = services_ctx()
        out = render_services(ctx)
        self.assertIn("### Services (m)", out)
        self.assertIn("3 services from 2 providers; status: 2 built, 1 not given.", out)
        self.assertIn("| Id | Service | Provided by | Operations | Status | Evidence |", out)

    def test_the_sentence_counts_distinct_providers_and_statuses(self):
        ctx, _ = services_ctx()
        self.assertIn("\n3 services from 2 providers; status: 2 built, 1 not given.\n", render_services(ctx))

    def test_a_blank_status_reads_not_given(self):
        ctx, _ = services_ctx()
        self.assertIn("| 3 | report:run | reporter | run | not given |  |", render_services(ctx))

    def test_a_five_column_table_has_an_empty_evidence_cell(self):
        ctx, _ = services_ctx(header=SVC_HEADER[:5], rows=[["1", "search:find", "ReaderApi", "find", "built"]])
        out = render_services(ctx)
        self.assertIn("| Evidence |", out)
        self.assertIn("| 1 | search:find | ReaderApi | find | built |  |", out)

    def test_a_long_operations_cell_is_clipped(self):
        long = "op " * 100
        ctx, _ = services_ctx(rows=[["1", "search:find", "ReaderApi", long, "built", ""]])
        out = render_services(ctx)
        self.assertIn(views.clip(long), out)
        self.assertNotIn(long, out)

    def test_other_tables_give_nothing(self):
        ctx, _ = services_ctx(heading="Access")
        self.assertEqual(render_services(ctx), "")
        ctx, _ = services_ctx(header=["#", "service", "offered by", "operations", "status"])
        self.assertEqual(render_services(ctx), "")

    def test_the_alignment_output_is_unchanged_by_a_services_record(self):
        corr = model.Record("m", "m/c.md", "c.md", "alignment", "Map", None, tables=[model.Table(
            "Correspondence", "", CORR, [["S1", "search: find", "reader", "close", "built"],
                                         ["S2", "report: run", "reporter", "close", "built"]])])
        member = SimpleNamespace(name="m", records=[corr])
        before = render_services(views.Ctx([member], {"m": {}}))
        self.assertNotEqual(before, "")
        member.records.append(services_rec())
        after = render_services(views.Ctx([member], {"m": {}}))
        self.assertTrue(after.startswith(before))
        self.assertGreater(len(after), len(before))

    def test_the_services_record_is_used(self):
        ctx, rec = services_ctx()
        render_services(ctx)
        self.assertTrue(any(r is rec for _m, r in ctx.used))

    def test_tables_render_in_member_record_table_order(self):
        a = services_rec("a.md", title="Alpha")
        b = services_rec("b.md", kind="flows", title="Beta")
        ctx = views.Ctx([SimpleNamespace(name="m", records=[a, b])], {"m": {}})
        out = render_services(ctx)
        self.assertLess(out.index("### Alpha (m)"), out.index("### Beta (m)"))


FLD_HEADER = ["#", "field", "data set", "type", "constraints", "status", "evidence"]
RUL_HEADER = ["#", "rule", "data set", "refuses", "status", "evidence"]


def information_rec(rel="d.md", kind="other", title="Contract", tables=None):
    if tables is None:
        tables = [
            model.Table("Data fields", "", FLD_HEADER, [
                ["1", "`a`", "`c1`", "string", "part of the key; required", "", "`f.yaml`"],
                ["2", "`b`", "`c1`", "numeric", "unit USD", "`built`", ""],
                ["3", "`c`", "`c2`", "", "", "", ""]]),
            model.Table("Data rules", "", RUL_HEADER, [
                ["1", "`r1`", "`c1`", "a null in a column", "", "`f.yaml`"],
                ["2", "`r2`", "`c1`", "a | b", "", ""]])]
    return model.Record("m", "m/" + rel, rel, kind, title, None, tables=tables)


def information_ctx(**kw):
    rec = information_rec(**kw)
    return views.Ctx([SimpleNamespace(name="m", records=[rec])], {"m": {}}), rec


def render_information(ctx):
    return views.GENERATORS["information"](ctx, None)


class InformationFormTests(unittest.TestCase):
    def test_fields_render(self):
        ctx, _ = information_ctx()
        out = render_information(ctx)
        self.assertIn("### Contract: fields (m)", out)
        self.assertIn("\n3 fields in 2 data sets; status: 2 not given, 1 built.\n", out)
        self.assertIn("| Id | Field | Data set | Type | Constraints | Status | Evidence |", out)
        self.assertIn("| 1 | `a` | `c1` | string | part of the key; required | not given | `f.yaml` |", out)

    def test_rules_render(self):
        ctx, _ = information_ctx()
        out = render_information(ctx)
        self.assertIn("### Contract: rules (m)", out)
        self.assertIn("\n2 rules on 1 data set; status: 2 not given.\n", out)
        self.assertIn("| Id | Rule | Data set | Refuses | Status | Evidence |", out)
        self.assertIn("| 2 | `r2` | `c1` | a \| b | not given |  |", out)

    def test_one_field_and_one_rule_take_the_singular(self):
        ctx, _ = information_ctx(tables=[
            model.Table("Data fields", "", FLD_HEADER, [["1", "a", "c1", "string", "", "", ""]]),
            model.Table("Data rules", "", RUL_HEADER, [["1", "r", "c1", "x", "", ""]])])
        out = render_information(ctx)
        self.assertIn("1 field in 1 data set; status: 1 not given.", out)
        self.assertIn("1 rule on 1 data set; status: 1 not given.", out)

    def test_a_blank_status_reads_not_given(self):
        ctx, _ = information_ctx()
        self.assertIn("| 3 | `c` | `c2` |  |  | not given |  |", render_information(ctx))

    def test_tables_without_the_evidence_column_have_an_empty_evidence_cell(self):
        ctx, _ = information_ctx(tables=[
            model.Table("Data fields", "", FLD_HEADER[:6], [["1", "a", "c1", "string", "req", "built"]]),
            model.Table("Data rules", "", RUL_HEADER[:5], [["1", "r", "c1", "x", ""]])])
        out = render_information(ctx)
        self.assertIn("| 1 | a | c1 | string | req | built |  |", out)
        self.assertIn("| 1 | r | c1 | x | not given |  |", out)

    def test_long_cells_are_not_clipped(self):
        long = "word " * 100
        ctx, _ = information_ctx(tables=[
            model.Table("Data fields", "", FLD_HEADER, [["1", "a", "c1", "string", long, "", ""]]),
            model.Table("Data rules", "", RUL_HEADER, [["1", "r", "c1", long, "", ""]])])
        out = render_information(ctx)
        self.assertEqual(out.count(long.strip()), 2)
        self.assertNotIn("...", out)

    def test_other_tables_give_nothing(self):
        ctx, _ = information_ctx(tables=[model.Table("Access", "", FLD_HEADER, [["1", "a", "c1", "s", "", "", ""]])])
        self.assertEqual(render_information(ctx), "")
        ctx, _ = information_ctx(tables=[model.Table("Data fields", "", ["#", "column", "data set", "type",
                                                                          "constraints", "status"], [])])
        self.assertEqual(render_information(ctx), "")
        ctx, _ = information_ctx(tables=[model.Table("Data rules", "", RUL_HEADER[:4], [])])
        self.assertEqual(render_information(ctx), "")

    def test_an_empty_table_says_so_with_no_status_sentence(self):
        ctx, _ = information_ctx(tables=[model.Table("Data fields", "", FLD_HEADER, []),
                                         model.Table("Data rules", "", RUL_HEADER, [])])
        out = render_information(ctx)
        self.assertIn("\nNo fields are written.\n", out)
        self.assertIn("\nNo rules are written.\n", out)
        self.assertNotIn("status:", out)

    def test_any_record_kind_qualifies_and_the_record_is_used(self):
        for kind in ("components", "flows", "alignment"):
            ctx, rec = information_ctx(kind=kind)
            self.assertNotEqual(render_information(ctx), "")
            self.assertTrue(any(r is rec for _m, r in ctx.used))

    def test_tables_render_in_member_record_table_order(self):
        a = information_rec("a.md", title="Alpha")
        b = information_rec("b.md", title="Beta")
        ctx = views.Ctx([SimpleNamespace(name="m", records=[a, b])], {"m": {}})
        out = render_information(ctx)
        order = [out.index(f"### {t}: {k} (m)") for t in ("Alpha", "Beta") for k in ("fields", "rules")]
        self.assertEqual(order, sorted(order))

    def test_the_catalogue_names_the_generator(self):
        v = next(x for x in catalogue.load()["views"] if x["key"] == "Rs-If")
        self.assertEqual((v["status"], v["generator"]), ("feeds", "information"))
        self.assertNotIn("needs", v)


ST_HEADER = ["Id", "State", "State of", "Declared at", "Status", "Evidence"]


def states_rec(rel="s.md", title="Flow", tables=None):
    if tables is None:
        tables = [model.Table("Operational states", "", ST_HEADER, [
            ["w/1", "Open", "Wf", "`s1`, `s2`", "", "`f.yaml`"],
            ["w/2", "Done", "Wf", "", "`built`", ""],
            ["x/1", "Idle", "Other", "", "", ""]])]
    return model.Record("m", "m/" + rel, rel, "other", title, None, tables=tables)


def states_ctx(recs=None):
    recs = recs or [states_rec()]
    return views.Ctx([SimpleNamespace(name="m", records=recs)], {"m": {}}), recs


def render_states(ctx):
    return views.GENERATORS["states"](ctx, None)


class StatesFormTests(unittest.TestCase):
    def test_found_by_heading_and_header(self):
        ctx, recs = states_ctx()
        out = render_states(ctx)
        self.assertIn("### Flow: states (m)", out)
        self.assertIn("\n3 states of 2 things; status: 2 not given, 1 built.\n", out)
        self.assertIn("| Id | State | State of | Declared at | Status | Evidence |", out)
        self.assertIn("| w/1 | Open | Wf | `s1`, `s2` | not given | `f.yaml` |", out)
        self.assertTrue(any(r is recs[0] for _m, r in ctx.used))

    def test_heading_match_is_casefolded_and_by_containment(self):
        ctx, _ = states_ctx([states_rec(tables=[model.Table("The OPERATIONAL STATES of x", "", ST_HEADER, [])])])
        self.assertIn("No states are written.", render_states(ctx))

    def test_wrong_header_or_heading_is_ignored(self):
        bad = ["Id", "Name", "State of", "Declared at", "Status"]
        for tb in (model.Table("Operational states", "", bad, [["1", "a", "b", "", ""]]),
                   model.Table("Operational states", "", ST_HEADER[:4], []),
                   model.Table("Steps", "", ST_HEADER, [["1", "a", "b", "", "", ""]])):
            ctx, _ = states_ctx([states_rec(tables=[tb])])
            self.assertEqual(render_states(ctx), "")

    def test_sixth_column_is_optional(self):
        tb = model.Table("Operational states", "", ST_HEADER[:5], [["1", "a", "b", "", "built"]])
        ctx, _ = states_ctx([states_rec(tables=[tb])])
        self.assertIn("| 1 | a | b |  | built |  |", render_states(ctx))

    def test_singular_and_plural(self):
        tb = model.Table("Operational states", "", ST_HEADER, [["1", "a", "b", "", "", ""]])
        ctx, _ = states_ctx([states_rec(tables=[tb])])
        self.assertIn("1 state of 1 thing; status: 1 not given.", render_states(ctx))
        ctx, _ = states_ctx()
        self.assertIn("3 states of 2 things", render_states(ctx))

    def test_long_cells_are_not_clipped(self):
        long = "word " * 100
        tb = model.Table("Operational states", "", ST_HEADER, [["1", "a", "b", long, "", ""]])
        ctx, _ = states_ctx([states_rec(tables=[tb])])
        out = render_states(ctx)
        self.assertEqual(out.count(long.strip()), 1)
        self.assertNotIn("...", out)

    def test_no_diagram_is_drawn(self):
        ctx, _ = states_ctx()
        out = render_states(ctx)
        self.assertNotIn("```", out)
        self.assertNotIn("->", out)

    def test_two_members_render_in_order(self):
        a, b = states_rec("a.md", "Alpha"), states_rec("b.md", "Beta")
        ctx = views.Ctx([SimpleNamespace(name="m", records=[a]), SimpleNamespace(name="n", records=[b])],
                        {"m": {}, "n": {}})
        out = render_states(ctx)
        self.assertLess(out.index("### Alpha: states (m)"), out.index("### Beta: states (n)"))

    def test_no_table_gives_no_section(self):
        ctx, _ = states_ctx([states_rec(tables=[])])
        self.assertEqual(render_states(ctx), "")

    def test_the_catalogue_names_the_generator(self):
        v = next(x for x in catalogue.load()["views"] if x["key"] == "Op-St")
        self.assertEqual((v["status"], v["generator"]), ("feeds", "states"))
        self.assertNotIn("needs", v)


def flow_ctx(*flows):
    recs = [model.Record("m", "m/" + stem + ".md", stem + ".md", "flows", "Flow " + stem, None) for stem, _s in flows]
    built = [model.Flow("m", rec, [model.StepRow("m", rec, 1, "1", [], [], "act", status="built",
                                                 protected=[model.Protection("not written", None, "")])],
                        security=sec) for rec, (_stem, sec) in zip(recs, flows)]
    ctx = views.Ctx([SimpleNamespace(name="m", records=recs)], {"m": {}}, connections=model.Connections(flows=built))
    return ctx, built


class SecurityFlowChoiceTests(unittest.TestCase):
    def test_flow_that_says_security_is_kept_whatever_its_name(self):
        ctx, built = flow_ctx(("approval", True), ("other", None))
        self.assertEqual(views.security_flows(ctx), [built[0]])
        out = views.GENERATORS["security-processes"](ctx, None)
        self.assertIn("Flow approval", out)
        self.assertNotIn("Flow other", out)

    def test_flow_that_says_not_security_is_never_kept(self):
        ctx, _built = flow_ctx(("need-to-know", False))
        self.assertEqual(views.security_flows(ctx), [])
        self.assertNotIn("Flow need-to-know", views.GENERATORS["security-processes"](ctx, None))

    def test_flow_that_says_nothing_is_kept_by_name_as_before(self):
        ctx, built = flow_ctx(("need-to-know", None), ("approval", None))
        self.assertEqual(views.security_flows(ctx), [built[0]])


if __name__ == "__main__":
    unittest.main()
