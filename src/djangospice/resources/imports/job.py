
from typing import Any

import tablib

from djangospice.core.payload import Payload
from djangospice.core.resolvers import resolve_class
from djangospice.queue import Job
from djangospice.resources import BaseResource

from .service import ImportService


class ImportJob(Job):
    """
    Background job for importing resource datasets.

    Processes large datasets in batches and reports execution progress.
    """

    batch_size = 500

    def __init__(self, *, resource_path: str, file_path: str, user_id: str, raise_errors: bool = True) -> None:

        super().__init__(user_id=user_id)

        self.resource_path = resource_path
        self.file_path = file_path
        self.raise_errors = raise_errors

    def get_resource(self) -> BaseResource:
        """Resolve and instantiate the resource."""

        resource_cls = resolve_class(self.resource_path)

        if (not isinstance(resource_cls, type) or not issubclass(resource_cls, BaseResource)):
            raise TypeError(f"{self.resource_path} is not a valid BaseResource.")

        return resource_cls()

    def handle(self) -> dict[str, Any]:
        """Execute the dataset import."""

        resource = self.get_resource()

        with ImportService(self.file_path) as dataset:

            total_rows = len(dataset)

            if total_rows == 0:
                return Payload(imported=0, message="No valid data found in file.").to_dict()

            for start in range(0, total_rows, self.batch_size):

                end = min(
                    start + self.batch_size,
                    total_rows,
                )

                # Preserve original dataset headers.
                batch = tablib.Dataset(headers=dataset.headers)
                batch.extend(dataset[start:end])

                # Import current batch.
                resource.import_data(dataset=batch, raise_errors=self.raise_errors)

                # Report progress.
                self.progress(current=end, total=total_rows, message=f"Importing records. {self.percent}% completed.")

            return Payload(imported=total_rows, message=f"Successfully imported {total_rows} records.").to_dict()
