from __future__ import annotations

import importlib.metadata
import pathlib
import shutil
import subprocess
from typing import Any

from sphinx.application import Sphinx
from sphinx.builders.latex import LaTeXBuilder
from sphinx.errors import SphinxError
from sphinx.util import logging

try:
    __version__ = importlib.metadata.version(__name__)
except importlib.metadata.PackageNotFoundError:  # pragma: no cover
    # No metadata is available, this could be because the tool is running from source
    __version__ = "dev"


logger = logging.getLogger(__name__)


class TectonicBuildError(SphinxError):
    category = "Tectonic build error"


class TectonicBuilder(LaTeXBuilder):
    """Generate Sphinx LaTeX output and compile it with Tectonic."""

    name = "tectonic"
    format = "latex"

    epilog = "The Tectonic-generated PDF files are in %(outdir)s."

    def finish(self) -> None:
        # Finish the normal LaTeX builder first:
        # - copy images
        # - write sphinxmessages.sty
        # - finish all LaTeX support output
        super().finish()

        executable = self.config.tectonic_executable

        if shutil.which(executable) is None:
            raise TectonicBuildError(f"Tectonic executable not found: {executable!r}")

        # self.document_data is populated by LaTeXBuilder.prepare_writing().
        # Entry layout:
        #   source_doc, target_tex, title, author, theme[, toctree_only]
        for document in self.document_data:
            target_name = document[1]
            tex_path = self.outdir / target_name

            if not tex_path.is_file():
                raise TectonicBuildError(f"Expected LaTeX file was not generated: {tex_path}")

            self._run_tectonic(executable, tex_path)

    def _run_tectonic(self, executable: str, tex_path: pathlib.Path) -> None:
        command = [
            executable,
            "-X",
            "compile",
            tex_path.name,
            "--outdir",
            str(self.outdir),
            *self.config.tectonic_args,
        ]

        logger.info("running tectonic for %s", tex_path.name)

        try:
            subprocess.run(command, cwd=self.outdir, check=True)
        except subprocess.CalledProcessError as error:
            raise TectonicBuildError(
                f"Tectonic failed for {tex_path.name} with exit status {error.returncode}"
            ) from error
        except OSError as error:
            raise TectonicBuildError(f"Could not execute Tectonic: {error}") from error


def setup(app: Sphinx) -> dict[str, Any]:
    # Ensure the built-in LaTeX builder and its configuration values,
    # transforms, themes, and support files are registered.
    app.setup_extension("sphinx.builders.latex")

    app.add_builder(TectonicBuilder)

    app.add_config_value(
        name="tectonic_executable",
        default="tectonic",
        rebuild="env",
        types={str},
        description="Path to the tectonic executable",
    )

    app.add_config_value(
        name="tectonic_args",
        default=list[str](),
        rebuild="env",
        types={list, tuple},
        description="Additional arguments for the tectonic execution",
    )

    return {
        "version": __version__,
        "parallel_read_safe": True,
        "parallel_write_safe": True,
    }
