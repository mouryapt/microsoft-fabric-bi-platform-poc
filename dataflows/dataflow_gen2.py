"""Microsoft Fabric Dataflow Gen2 — transformation pipeline with output destinations."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class TransformationStep(Enum):
    FILTER_ROWS = "FilterRows"
    RENAME_COLUMN = "RenameColumn"
    ADD_COLUMN = "AddColumn"
    GROUP_BY = "GroupBy"
    MERGE_QUERIES = "MergeQueries"
    REMOVE_DUPLICATES = "RemoveDuplicates"
    CHANGE_TYPE = "ChangeType"
    SORT = "Sort"


class OutputDestination(Enum):
    LAKEHOUSE = "Lakehouse"
    WAREHOUSE = "Warehouse"
    ONELAKE = "OneLake"
    AZURE_SQL = "AzureSQL"


class RefreshSchedule(Enum):
    HOURLY = "Hourly"
    DAILY = "Daily"
    WEEKLY = "Weekly"
    MANUAL = "Manual"


class DataflowStatus(Enum):
    DRAFT = "Draft"
    PUBLISHED = "Published"
    RUNNING = "Running"
    SUCCEEDED = "Succeeded"
    FAILED = "Failed"


@dataclass
class DataflowTransformation:
    """Single transformation step in a Dataflow Gen2 query."""

    step_id: str
    step_name: str
    step_type: TransformationStep
    parameters: dict = field(default_factory=dict)
    depends_on: list[str] = field(default_factory=list)

    @property
    def is_aggregation(self) -> bool:
        return self.step_type == TransformationStep.GROUP_BY

    @property
    def is_join(self) -> bool:
        return self.step_type == TransformationStep.MERGE_QUERIES

    @property
    def has_dependencies(self) -> bool:
        return len(self.depends_on) > 0


@dataclass
class DataflowOutput:
    """Output destination configuration for a Dataflow Gen2."""

    output_id: str
    destination: OutputDestination
    destination_table: str
    workspace_id: str
    refresh_schedule: RefreshSchedule = RefreshSchedule.DAILY
    truncate_on_refresh: bool = False
    row_count: int = 0

    def record_refresh(self, rows_written: int) -> None:
        self.row_count = rows_written

    @property
    def is_incremental(self) -> bool:
        return not self.truncate_on_refresh


@dataclass
class DataflowGen2:
    """Microsoft Fabric Dataflow Gen2 — low-code ETL with Power Query transformations."""

    dataflow_id: str
    dataflow_name: str
    workspace_id: str
    status: DataflowStatus = DataflowStatus.DRAFT
    _transformations: list[DataflowTransformation] = field(default_factory=list)
    _outputs: list[DataflowOutput] = field(default_factory=list)
    refresh_count: int = 0
    last_error: str = ""

    def add_transformation(self, step: DataflowTransformation) -> None:
        self._transformations.append(step)

    def add_output(self, output: DataflowOutput) -> None:
        self._outputs.append(output)

    def publish(self) -> None:
        self.status = DataflowStatus.PUBLISHED

    def start_refresh(self) -> None:
        self.status = DataflowStatus.RUNNING

    def complete_refresh(self) -> None:
        self.status = DataflowStatus.SUCCEEDED
        self.refresh_count += 1

    def fail_refresh(self, error: str) -> None:
        self.status = DataflowStatus.FAILED
        self.last_error = error

    @property
    def is_published(self) -> bool:
        return self.status != DataflowStatus.DRAFT

    @property
    def is_running(self) -> bool:
        return self.status == DataflowStatus.RUNNING

    @property
    def is_failed(self) -> bool:
        return self.status == DataflowStatus.FAILED

    def get_transformation_sequence(self) -> list[str]:
        """Return topologically ordered step IDs respecting dependencies."""
        completed: list[str] = []
        remaining = list(self._transformations)
        iterations = 0
        max_iterations = len(remaining) + 1

        while remaining:
            iterations += 1
            if iterations > max_iterations:
                raise ValueError("Circular dependency detected in transformation steps")
            for step in list(remaining):
                if all(dep in completed for dep in step.depends_on):
                    completed.append(step.step_id)
                    remaining.remove(step)

        return completed

    def validate_dataflow(self) -> list[str]:
        errors = []
        step_ids = {s.step_id for s in self._transformations}
        for step in self._transformations:
            for dep in step.depends_on:
                if dep not in step_ids:
                    errors.append(
                        f"Step '{step.step_id}' depends on unknown step '{dep}'"
                    )
        if not self._outputs:
            errors.append("Dataflow has no output destinations configured")
        return errors

    def get_outputs_by_destination(self, destination: OutputDestination) -> list[DataflowOutput]:
        return [o for o in self._outputs if o.destination == destination]

    def get_dataflow_summary(self) -> dict:
        return {
            "dataflow_name": self.dataflow_name,
            "status": self.status.value,
            "transformation_steps": len(self._transformations),
            "aggregations": len([s for s in self._transformations if s.is_aggregation]),
            "joins": len([s for s in self._transformations if s.is_join]),
            "output_destinations": len(self._outputs),
            "refresh_count": self.refresh_count,
        }
