"""Tests for Microsoft Fabric Dataflow Gen2 transformation pipeline and output destinations."""
import pytest
from dataflows.dataflow_gen2 import (
    DataflowGen2,
    DataflowOutput,
    DataflowStatus,
    DataflowTransformation,
    OutputDestination,
    RefreshSchedule,
    TransformationStep,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def dataflow():
    return DataflowGen2("DF-001", "Sales Transformation", "WS-ANALYTICS")


@pytest.fixture
def filter_step():
    return DataflowTransformation(
        "STP-001", "Filter Active Customers", TransformationStep.FILTER_ROWS,
        parameters={"column": "status", "value": "Active"},
    )


@pytest.fixture
def rename_step():
    return DataflowTransformation(
        "STP-002", "Rename CustomerID", TransformationStep.RENAME_COLUMN,
        parameters={"old_name": "CustomerID", "new_name": "customer_id"},
        depends_on=["STP-001"],
    )


@pytest.fixture
def group_step():
    return DataflowTransformation(
        "STP-003", "Group by Region", TransformationStep.GROUP_BY,
        parameters={"group_by": ["region"], "agg": {"total_sales": "SUM(amount)"}},
        depends_on=["STP-002"],
    )


@pytest.fixture
def merge_step():
    return DataflowTransformation(
        "STP-004", "Merge Customer Dim", TransformationStep.MERGE_QUERIES,
        parameters={"left": "Sales", "right": "Customer", "on": "customer_id"},
    )


@pytest.fixture
def lakehouse_output():
    return DataflowOutput(
        "OUT-001", OutputDestination.LAKEHOUSE,
        "lh_silver.fact_sales_clean", "WS-ANALYTICS",
        RefreshSchedule.DAILY,
    )


@pytest.fixture
def warehouse_output():
    return DataflowOutput(
        "OUT-002", OutputDestination.WAREHOUSE,
        "wh_gold.fact_sales_agg", "WS-ANALYTICS",
        RefreshSchedule.DAILY,
        truncate_on_refresh=True,
    )


# ---------------------------------------------------------------------------
# DataflowTransformation tests
# ---------------------------------------------------------------------------

def test_step_default_no_dependencies(filter_step):
    assert not filter_step.has_dependencies


def test_step_with_dependencies(rename_step):
    assert rename_step.has_dependencies
    assert "STP-001" in rename_step.depends_on


def test_step_is_aggregation(group_step):
    assert group_step.is_aggregation


def test_step_not_aggregation(filter_step):
    assert not filter_step.is_aggregation


def test_step_is_join(merge_step):
    assert merge_step.is_join


def test_step_not_join(filter_step):
    assert not filter_step.is_join


# ---------------------------------------------------------------------------
# DataflowOutput tests
# ---------------------------------------------------------------------------

def test_output_incremental_by_default(lakehouse_output):
    assert lakehouse_output.is_incremental


def test_output_truncate_not_incremental(warehouse_output):
    assert not warehouse_output.is_incremental


def test_output_record_refresh(lakehouse_output):
    lakehouse_output.record_refresh(50000)
    assert lakehouse_output.row_count == 50000


# ---------------------------------------------------------------------------
# DataflowGen2 tests
# ---------------------------------------------------------------------------

def test_dataflow_default_status_draft(dataflow):
    assert dataflow.status == DataflowStatus.DRAFT


def test_dataflow_publish(dataflow):
    dataflow.publish()
    assert dataflow.is_published


def test_dataflow_draft_not_published(dataflow):
    assert not dataflow.is_published


def test_dataflow_start_refresh(dataflow):
    dataflow.publish()
    dataflow.start_refresh()
    assert dataflow.is_running


def test_dataflow_complete_refresh(dataflow):
    dataflow.publish()
    dataflow.start_refresh()
    dataflow.complete_refresh()
    assert dataflow.status == DataflowStatus.SUCCEEDED
    assert dataflow.refresh_count == 1


def test_dataflow_fail_refresh(dataflow):
    dataflow.publish()
    dataflow.start_refresh()
    dataflow.fail_refresh("Connection timeout")
    assert dataflow.is_failed
    assert "timeout" in dataflow.last_error


def test_dataflow_transformation_sequence(dataflow, filter_step, rename_step, group_step):
    dataflow.add_transformation(filter_step)
    dataflow.add_transformation(rename_step)
    dataflow.add_transformation(group_step)
    order = dataflow.get_transformation_sequence()
    assert order.index("STP-001") < order.index("STP-002")
    assert order.index("STP-002") < order.index("STP-003")


def test_dataflow_transformation_sequence_independent_steps(dataflow, filter_step, merge_step):
    dataflow.add_transformation(filter_step)
    dataflow.add_transformation(merge_step)
    order = dataflow.get_transformation_sequence()
    assert "STP-001" in order
    assert "STP-004" in order


def test_dataflow_validate_clean(dataflow, filter_step, lakehouse_output):
    dataflow.add_transformation(filter_step)
    dataflow.add_output(lakehouse_output)
    assert dataflow.validate_dataflow() == []


def test_dataflow_validate_missing_dependency(dataflow, rename_step, lakehouse_output):
    # rename_step depends on STP-001 which is not added
    dataflow.add_transformation(rename_step)
    dataflow.add_output(lakehouse_output)
    errors = dataflow.validate_dataflow()
    assert any("STP-001" in e for e in errors)


def test_dataflow_validate_no_outputs(dataflow, filter_step):
    dataflow.add_transformation(filter_step)
    errors = dataflow.validate_dataflow()
    assert any("no output" in e.lower() for e in errors)


def test_dataflow_get_outputs_by_destination(dataflow, lakehouse_output, warehouse_output):
    dataflow.add_output(lakehouse_output)
    dataflow.add_output(warehouse_output)
    lh_outputs = dataflow.get_outputs_by_destination(OutputDestination.LAKEHOUSE)
    assert len(lh_outputs) == 1
    wh_outputs = dataflow.get_outputs_by_destination(OutputDestination.WAREHOUSE)
    assert len(wh_outputs) == 1


def test_dataflow_summary(dataflow, filter_step, rename_step, group_step, merge_step, lakehouse_output):
    dataflow.add_transformation(filter_step)
    dataflow.add_transformation(rename_step)
    dataflow.add_transformation(group_step)
    dataflow.add_transformation(merge_step)
    dataflow.add_output(lakehouse_output)
    dataflow.publish()
    dataflow.start_refresh()
    dataflow.complete_refresh()
    s = dataflow.get_dataflow_summary()
    assert s["transformation_steps"] == 4
    assert s["aggregations"] == 1
    assert s["joins"] == 1
    assert s["output_destinations"] == 1
    assert s["refresh_count"] == 1
