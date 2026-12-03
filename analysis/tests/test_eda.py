"""Synthetic T11 checks; no Olist, database, network or secret required.

David Lafuente (@davidlafuentem), assisted by OpenCode. Expected values come
from T01's handwritten cases, not from the implementation under test.
"""

import copy
import ast
import json
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import nbformat
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import eda
import run_notebook
from check_t01_examples import evaluate


def synthetic(data):
    orders = pd.DataFrame(data["orders"]).rename(columns={
        "id": "pedido", "person": "persona", "state": "estado_cliente",
        "purchase": "fecha_compra", "actual": "fecha_entrega", "estimated": "fecha_estimada"})
    for field in ["fecha_compra", "fecha_entrega", "fecha_estimada"]:
        orders[field] = pd.to_datetime(orders[field])
    items = pd.DataFrame(data["items"]).rename(columns={
        "order": "pedido", "item": "articulo", "product": "producto", "seller": "vendedor",
        "category": "categoria_original", "english": "categoria_traducida", "price": "precio", "freight": "flete"})
    items["price_cents"] = eda.money_cents(items.precio, "price")
    items["freight_value_cents"] = eda.money_cents(items.flete, "freight_value")
    payments = pd.DataFrame(data["payments"]).rename(columns={
        "order": "pedido", "sequence": "secuencia", "installments": "cuotas", "value": "importe"})
    payments["payment_value_cents"] = eda.money_cents(payments.importe, "payment_value")
    # Fictional modalities only for diagnostic grouping; T01's handwritten
    # monetary/filter oracle remains unchanged and makes no modality assumption.
    payments["tipo"] = payments.secuencia.map(lambda value: "voucher" if value > 1 else "credit_card")
    return eda.Selection(orders, items, payments)


class EDAExamples(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((eda.ROOT / "docs/verification/t01_examples.json").read_text())
        self.view = synthetic(self.data)

    def test_all_seven_t01_cases_and_independent_oracle(self):
        for case in self.data["cases"]:
            with self.subTest(case=case["name"]):
                result = eda.summary(eda.select(self.view, case["start"], case["end"], case["states"]))
                expected = case["expected"]
                self.assertEqual(evaluate(self.data, case), expected)
                self.assertEqual({key: result[key] for key in expected}, expected)

    def test_multiple_sides_aggregated_before_join(self):
        result = eda.per_order(self.view).set_index("pedido")
        self.assertEqual(int(result.loc["O1", "products_cents"]), 3000)
        self.assertEqual(int(result.loc["O1", "payments_cents"]), 3300)
        self.assertEqual(len(result), 6)
        self.assertTrue(pd.isna(result.loc["O4", "payments_cents"]))

    def test_known_zero_payment_is_not_absence(self):
        data = copy.deepcopy(self.data)
        data["payments"] = [row for row in data["payments"] if row["order"] == "O3" and row["sequence"] == 1]
        selected = eda.select(synthetic(data), states=["RJ"])
        self.assertEqual(eda.summary(selected)["payments"], "0.00")
        self.assertEqual(eda.summary(selected)["missing_payment_orders"], 0)

    def test_invalid_money_and_duplicates_not_repaired(self):
        for raw in ["", "NaN", "Infinity", "-1.00", "0.005", "1e2"]:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                eda.money_cents(pd.Series([raw]), "payment_value")
        with self.assertRaises(ValueError):
            eda.unique(pd.DataFrame({"key": ["A", "A"]}), ["key"], "synthetic")

    def test_invalid_dates_distinct_from_missing(self):
        with self.assertRaises(ValueError):
            eda.parsed_date(pd.Series(["not-a-date"], name="actual"))
        self.assertTrue(pd.isna(eda.parsed_date(pd.Series([""], name="actual")).iloc[0]))
        with self.assertRaises(ValueError):
            eda.parsed_date(pd.Series([""], name="purchase"), required=True)

    def test_incoherent_estimated_date_excluded(self):
        orders = self.view.orders.copy()
        orders.loc[orders.pedido == "O1", "fecha_estimada"] = pd.Timestamp("2016-12-31")
        result = eda.summary(eda.Selection(orders, self.view.items, self.view.payments))
        self.assertEqual(result["excluded_dates"], 3)
        self.assertEqual(result["late_percent"], "33.33")

    def test_empty_states_and_invalid_interval(self):
        self.assertEqual(eda.summary(eda.select(self.view, states=[]))["orders"], 0)
        self.assertEqual(eda.summary(eda.select(self.view, states=None))["orders"], 6)
        with self.assertRaises(ValueError):
            eda.select(self.view, "2018-01-01", "2017-01-01")

    def test_categories_keep_missing_and_untranslated(self):
        result = eda.category_concentration(self.view)
        self.assertIn("pc_gamer", set(result.etiqueta))
        self.assertIn("Sin categoría", set(result.etiqueta))
        self.assertEqual(result.productos_BRL.sum(), 330.0)

    def test_missing_payment_state_keeps_unavailable_and_zero(self):
        data = copy.deepcopy(self.data)
        data["payments"] = [row for row in data["payments"] if row["order"] == "O3" and row["sequence"] == 1]
        result = eda.state_concentration(synthetic(data))
        self.assertEqual(result.loc["RJ", "importe_pagos_BRL"], "0.00")
        self.assertIsNone(result.loc["SP", "importe_pagos_BRL"])

    def test_hash_refuses_tampered_source(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            filename = next(iter(eda.FILES.values()))[0]
            (path / filename).write_text("synthetic changed data")
            with self.assertRaisesRegex(ValueError, "Hash distinto"):
                eda.verify_inputs(path)

    def test_tail_ties_are_not_deleted(self):
        values = pd.Series([100] * 100)
        result = eda.tail_diagnostic(values)
        self.assertEqual(result["records_above"], 0)
        self.assertEqual(len(values), 100)


class MonetaryDiagnosticChecks(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((eda.ROOT / "docs/verification/t01_examples.json").read_text())
        changes = {("O1", 1): "13.02", ("O2", 1): "43.99",
                   ("O3", 2): "56.00", ("O5", 1): "76.00"}
        for row in self.data["payments"]:
            row["value"] = changes.get((row["order"], row["sequence"]), row["value"])
        self.view = synthetic(self.data)

    def test_signed_and_absolute_differences_do_not_cancel_cases(self):
        report, _ = eda.monetary_diagnostic(self.view)
        # Five comparable orders: +.02, -.01, +1.00, -1.00, .00; O4 has no payment.
        expected = {"compared_orders": 5, "excluded_without_payment_records": 1,
                    "positive_orders": 2, "negative_orders": 2, "equal_orders": 1,
                    "net_difference_BRL": "0.01", "absolute_difference_BRL": "2.03",
                    "positive_difference_sum_BRL": "1.02", "negative_difference_sum_BRL": "-1.01",
                    "one_cent_difference_orders": 1, "over_one_cent_difference_orders": 3,
                    "mismatch_percent_of_comparable_orders": "80.00", "cause_status": "not_established"}
        self.assertEqual({key: report[key] for key in expected}, expected)

    def test_all_groupings_partition_comparable_orders(self):
        report, tables = eda.monetary_diagnostic(self.view)
        for name, table in tables.items():
            with self.subTest(grouping=name):
                self.assertEqual(int(table.pedidos_comparables.sum()), 5)
                self.assertEqual(int(table.con_diferencia.sum()), 4)
                self.assertEqual(sum(Decimal(value) for value in table.diferencia_absoluta_BRL),
                                 Decimal(report["absolute_difference_BRL"]))

    def test_known_zero_payment_remains_comparable(self):
        data = copy.deepcopy(self.data)
        data["payments"] = [row for row in data["payments"]
                            if not (row["order"] == "O3" and row["sequence"] == 2)]
        rows = eda.payment_comparison_rows(synthetic(data)).set_index("pedido")
        self.assertEqual(int(rows.loc["O3", "payments_cents"]), 0)
        self.assertEqual(int(rows.loc["O3", "difference_cents"]), -5500)
        self.assertNotIn("O4", rows.index)

    def test_duplicate_payment_key_blocks_instead_of_deduplicating(self):
        view = eda.Selection(self.view.orders, self.view.items,
                             pd.concat([self.view.payments, self.view.payments.iloc[:1]]))
        with self.assertRaisesRegex(ValueError, "duplicada"):
            eda.monetary_diagnostic(view)

    def test_independent_original_text_check_detects_aggregation_error(self):
        orders = pd.DataFrame({"order_id": [*self.view.orders.pedido, "not-selected"],
                               "order_status": ["delivered"] * 7})
        source = eda.Source({
            "orders": orders,
            "order_items": self.view.items.rename(columns={"pedido": "order_id", "precio": "price",
                                                           "flete": "freight_value"}),
            "order_payments": self.view.payments.rename(columns={"pedido": "order_id", "importe": "payment_value"}),
        }, {}, {})
        self.assertEqual(eda.verify_raw_comparisons(source, self.view)["status"], "passed")
        wrong_items = self.view.items.copy()
        wrong_items.loc[0, "price_cents"] += 1
        with self.assertRaisesRegex(ValueError, "no coincide"):
            eda.verify_raw_comparisons(source, eda.Selection(self.view.orders, wrong_items, self.view.payments))

    def test_no_payment_records_produces_no_comparisons(self):
        view = eda.Selection(self.view.orders, self.view.items, self.view.payments.iloc[:0])
        report, _ = eda.monetary_diagnostic(view)
        self.assertEqual(report["compared_orders"], 0)
        self.assertEqual(report["excluded_without_payment_records"], 6)
        self.assertIsNone(report["mismatch_percent_of_comparable_orders"])
        self.assertIsNone(report["absolute_difference_percent_of_compared_payments"])


class ExecutorChecks(unittest.TestCase):
    def test_explicit_promotion_keeps_backup_and_refuses_stale_content(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            run = root / "analysis/results/synthetic"
            run.mkdir(parents=True)
            source = root / "analysis/olist_eda.ipynb"
            notebook = nbformat.v4.new_notebook(cells=[nbformat.v4.new_code_cell("print('synthetic')")])
            nbformat.write(notebook, source)
            original = source.read_bytes()
            contract = root / "contract.md"
            contract.write_text("synthetic contract")
            result = copy.deepcopy(notebook)
            result.cells[0].outputs = [nbformat.v4.new_output("display_data", data={
                "application/json": {"status": "passed", "source_tables_checked": 9}})]
            executed = run / "olist_eda.executed.ipynb"
            nbformat.write(result, executed)
            checks = run / "checks.json"
            checks.write_text('{"status":"passed"}')
            evidence = {
                "technical_status": "succeeded", "numerical_status": "passed",
                "source_cells_sha256": run_notebook.notebook_source_hash(source),
                "relevant_files_sha256": {"synthetic.py": "same"},
                "contract": {"path": "contract.md", "sha256": eda.sha256(contract)},
                "executed_notebook_sha256": eda.sha256(executed),
                "checks_sha256": eda.sha256(checks),
            }
            (run / "t11.json").write_text(json.dumps(evidence))
            with patch.object(run_notebook, "ROOT", root), patch.object(run_notebook, "NOTEBOOK", source):
                with patch.object(run_notebook, "relevant_sources", return_value={"synthetic.py": "changed"}):
                    with self.assertRaisesRegex(ValueError, "código relevante"):
                        run_notebook.promote(run)
                self.assertEqual(source.read_bytes(), original)
                with patch.object(run_notebook, "relevant_sources", return_value={"synthetic.py": "same"}):
                    self.assertEqual(run_notebook.promote(run), 0)
                    self.assertEqual((run / "source.before-promotion.ipynb").read_bytes(), original)
                    self.assertEqual(nbformat.read(source, as_version=4).cells[0].source,
                                     notebook.cells[0].source)
                    with self.assertRaisesRegex(ValueError, "copia previa"):
                        run_notebook.promote(run)

    def test_notebook_source_cells_parse_and_outputs_do_not_define_code_identity(self):
        notebook = nbformat.read(run_notebook.NOTEBOOK, as_version=4)
        for cell in notebook.cells:
            if cell.cell_type == "code":
                ast.parse(cell.source)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "copy.ipynb"
            nbformat.write(notebook, path)
            before = run_notebook.notebook_source_hash(path)
            code = next(cell for cell in notebook.cells if cell.cell_type == "code")
            code.outputs = [nbformat.v4.new_output("stream", name="stdout", text="synthetic output")]
            nbformat.write(notebook, path)
            self.assertEqual(before, run_notebook.notebook_source_hash(path))
            code.source += "\n# source changed"
            nbformat.write(notebook, path)
            self.assertNotEqual(before, run_notebook.notebook_source_hash(path))

    def test_technical_execution_does_not_imply_numerical_validation(self):
        notebook = nbformat.v4.new_notebook(cells=[nbformat.v4.new_code_cell("print('success')")])
        with self.assertRaises(ValueError):
            run_notebook.numerical_checks(notebook)
        notebook.cells[0].outputs = [nbformat.v4.new_output(
            "display_data", data={"application/json": {"status": "failed", "source_tables_checked": 9}})]
        with self.assertRaises(ValueError):
            run_notebook.numerical_checks(notebook)
        notebook.cells[0].outputs[0].data["application/json"]["status"] = "passed"
        self.assertEqual(run_notebook.numerical_checks(notebook)["status"], "passed")


if __name__ == "__main__":
    unittest.main()
