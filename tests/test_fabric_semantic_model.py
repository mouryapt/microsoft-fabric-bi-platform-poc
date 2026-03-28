"""Tests for Microsoft Fabric BI semantic model — DirectLake, measures, relationships, RLS."""
import pytest
from semantic.fabric_semantic_model import (
    FabricSemanticModel,
    MeasureType,
    RelationshipCardinality,
    RLSOperator,
    RLSRule,
    SemanticMeasure,
    SemanticTable,
    StorageMode,
    TableRelationship,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def model():
    return FabricSemanticModel("MDL-001", "Sales Analytics Model", "WS-ANALYTICS")


@pytest.fixture
def sales_table():
    return SemanticTable(
        "TBL-001", "Sales", "lh_gold.fact_sales",
        StorageMode.DIRECT_LAKE,
        columns=["order_id", "customer_id", "amount", "order_date"],
    )


@pytest.fixture
def customer_table():
    return SemanticTable(
        "TBL-002", "Customer", "lh_gold.dim_customer",
        StorageMode.DIRECT_LAKE,
        columns=["customer_id", "customer_name", "region"],
    )


@pytest.fixture
def date_table():
    t = SemanticTable(
        "TBL-003", "Date", "lh_gold.dim_date",
        StorageMode.DIRECT_LAKE,
        columns=["date_key", "year", "quarter", "month"],
        is_date_table=True,
    )
    return t


@pytest.fixture
def total_sales_measure():
    return SemanticMeasure(
        "MSR-001", "Total Sales",
        "SUM(Sales[amount])",
        format_string="£#,##0",
    )


@pytest.fixture
def ytd_measure():
    return SemanticMeasure(
        "MSR-002", "YTD Sales",
        "TOTALYTD([Total Sales], Date[date_key])",
        format_string="£#,##0",
        measure_type=MeasureType.CALCULATED,
    )


@pytest.fixture
def hidden_measure():
    return SemanticMeasure(
        "MSR-003", "_Base Amount",
        "SUM(Sales[amount])",
        is_hidden=True,
    )


@pytest.fixture
def kpi_measure():
    return SemanticMeasure(
        "MSR-004", "Sales Target KPI",
        "DIVIDE([Total Sales], [Target Sales])",
        measure_type=MeasureType.KPI,
    )


@pytest.fixture
def sales_customer_rel():
    return TableRelationship(
        "REL-001", "Sales", "customer_id", "Customer", "customer_id",
        RelationshipCardinality.MANY_TO_ONE,
    )


@pytest.fixture
def rls_region_rule():
    return RLSRule(
        "RLS-001", "RegionManagers", "Customer", "region",
        RLSOperator.EQUALS, "North",
    )


# ---------------------------------------------------------------------------
# SemanticMeasure tests
# ---------------------------------------------------------------------------

def test_measure_default_visible(total_sales_measure):
    assert total_sales_measure.is_visible


def test_measure_hidden_not_visible(hidden_measure):
    assert not hidden_measure.is_visible


def test_measure_calculated(ytd_measure):
    assert ytd_measure.is_calculated


def test_measure_base_not_calculated(total_sales_measure):
    assert not total_sales_measure.is_calculated


def test_measure_kpi(kpi_measure):
    assert kpi_measure.is_kpi


def test_measure_base_not_kpi(total_sales_measure):
    assert not total_sales_measure.is_kpi


# ---------------------------------------------------------------------------
# SemanticTable tests
# ---------------------------------------------------------------------------

def test_table_is_direct_lake(sales_table):
    assert sales_table.is_direct_lake


def test_table_directquery_not_direct_lake():
    t = SemanticTable("T", "T", "src.T", StorageMode.DIRECTQUERY)
    assert not t.is_direct_lake


def test_table_add_measure(sales_table, total_sales_measure):
    sales_table.add_measure(total_sales_measure)
    assert sales_table.measure_count == 1


def test_table_get_visible_measures(sales_table, total_sales_measure, hidden_measure):
    sales_table.add_measure(total_sales_measure)
    sales_table.add_measure(hidden_measure)
    visible = sales_table.get_visible_measures()
    assert len(visible) == 1
    assert visible[0].name == "Total Sales"


def test_table_get_kpi_measures(sales_table, kpi_measure, total_sales_measure):
    sales_table.add_measure(kpi_measure)
    sales_table.add_measure(total_sales_measure)
    kpis = sales_table.get_kpi_measures()
    assert len(kpis) == 1
    assert kpis[0].name == "Sales Target KPI"


def test_date_table_flag(date_table):
    assert date_table.is_date_table


def test_non_date_table_flag(sales_table):
    assert not sales_table.is_date_table


# ---------------------------------------------------------------------------
# TableRelationship tests
# ---------------------------------------------------------------------------

def test_relationship_active_by_default(sales_customer_rel):
    assert sales_customer_rel.is_active


def test_relationship_not_many_to_many(sales_customer_rel):
    assert not sales_customer_rel.is_many_to_many


def test_relationship_many_to_many():
    rel = TableRelationship(
        "R", "A", "col", "B", "col",
        RelationshipCardinality.MANY_TO_MANY,
    )
    assert rel.is_many_to_many


# ---------------------------------------------------------------------------
# RLSRule tests
# ---------------------------------------------------------------------------

def test_rls_equals_match(rls_region_rule):
    assert rls_region_rule.evaluate("North")


def test_rls_equals_no_match(rls_region_rule):
    assert not rls_region_rule.evaluate("South")


def test_rls_in_list_match():
    rule = RLSRule("R", "Mgr", "T", "region", RLSOperator.IN_LIST, "North, South, East")
    assert rule.evaluate("South")


def test_rls_in_list_no_match():
    rule = RLSRule("R", "Mgr", "T", "region", RLSOperator.IN_LIST, "North, South")
    assert not rule.evaluate("West")


def test_rls_username_match():
    rule = RLSRule("R", "Role", "T", "owner", RLSOperator.USERNAME, "")
    assert rule.evaluate("alice@company.com", username="alice@company.com")


def test_rls_username_no_match():
    rule = RLSRule("R", "Role", "T", "owner", RLSOperator.USERNAME, "")
    assert not rule.evaluate("alice@company.com", username="bob@company.com")


# ---------------------------------------------------------------------------
# FabricSemanticModel tests
# ---------------------------------------------------------------------------

def test_model_register_and_get_table(model, sales_table):
    model.register_table(sales_table)
    assert model.get_table("Sales") is not None


def test_model_get_unknown_table_returns_none(model):
    assert model.get_table("UNKNOWN") is None


def test_model_get_direct_lake_tables(model, sales_table, customer_table):
    model.register_table(sales_table)
    model.register_table(customer_table)
    import_table = SemanticTable("T", "Imported", "src", StorageMode.IMPORT)
    model.register_table(import_table)
    dl_tables = model.get_direct_lake_tables()
    assert len(dl_tables) == 2


def test_model_add_and_get_active_relationship(model, sales_table, customer_table, sales_customer_rel):
    model.register_table(sales_table)
    model.register_table(customer_table)
    model.add_relationship(sales_customer_rel)
    assert len(model.get_active_relationships()) == 1


def test_model_inactive_relationship_excluded(model, sales_table, customer_table):
    model.register_table(sales_table)
    model.register_table(customer_table)
    rel = TableRelationship("R", "Sales", "c", "Customer", "c", is_active=False)
    model.add_relationship(rel)
    assert model.get_active_relationships() == []


def test_model_get_rls_rules_for_role(model, customer_table, rls_region_rule):
    model.register_table(customer_table)
    model.add_rls_rule(rls_region_rule)
    rules = model.get_rls_rules_for_role("RegionManagers")
    assert len(rules) == 1


def test_model_rls_different_role_not_returned(model, customer_table, rls_region_rule):
    model.register_table(customer_table)
    model.add_rls_rule(rls_region_rule)
    assert model.get_rls_rules_for_role("Admins") == []


def test_model_get_all_measures(model, sales_table, total_sales_measure, ytd_measure):
    sales_table.add_measure(total_sales_measure)
    sales_table.add_measure(ytd_measure)
    model.register_table(sales_table)
    assert len(model.get_all_measures()) == 2


def test_model_validate_clean(model, sales_table, customer_table, sales_customer_rel):
    model.register_table(sales_table)
    model.register_table(customer_table)
    model.add_relationship(sales_customer_rel)
    assert model.validate_model() == []


def test_model_validate_missing_rel_table(model, sales_table):
    model.register_table(sales_table)
    rel = TableRelationship("R", "Sales", "c", "MissingTable", "c")
    model.add_relationship(rel)
    errors = model.validate_model()
    assert any("MissingTable" in e for e in errors)


def test_model_validate_missing_rls_table(model, rls_region_rule):
    # Customer table not registered
    model.add_rls_rule(rls_region_rule)
    errors = model.validate_model()
    assert any("Customer" in e for e in errors)


def test_model_summary(model, sales_table, customer_table, total_sales_measure, hidden_measure, sales_customer_rel, rls_region_rule):
    sales_table.add_measure(total_sales_measure)
    sales_table.add_measure(hidden_measure)
    model.register_table(sales_table)
    model.register_table(customer_table)
    model.add_relationship(sales_customer_rel)
    model.add_rls_rule(rls_region_rule)
    s = model.get_model_summary()
    assert s["total_tables"] == 2
    assert s["total_measures"] == 2
    assert s["visible_measures"] == 1
    assert s["active_relationships"] == 1
    assert s["rls_roles"] == 1
