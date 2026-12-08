"""Print through the add-on's CUPS with Home Print's own client, no paper.

Needs the add-on container running with host networking and
``virtual_printer: true``, and a checkout of ada-kilinc/home-print with its
test requirements; see the e2e step in .github/workflows/cups.yml. Run with
``E2E_CUPS=1 E2E_CUPS_CONTAINER=<name> HOME_PRINT_PATH=<checkout>
pytest -q cups/tests/e2e``.
On a Mac, whose own CUPS owns port 631, publish the ports elsewhere and set
``E2E_CUPS_PORT`` and ``E2E_PAGE_PORT``.
"""

import asyncio
import os
import subprocess
import sys
import urllib.error
import urllib.request

import pytest

if os.environ.get("E2E_CUPS") != "1":
    pytest.skip("set E2E_CUPS=1 to run", allow_module_level=True)

sys.path.insert(0, os.environ.get("HOME_PRINT_PATH", "../home-print"))

import aiohttp  # noqa: E402
from custom_components.home_print.client import HomePrintClient  # noqa: E402
from custom_components.home_print.models import PrintOptions  # noqa: E402

QUEUE = "/printers/Home_Print_Virtual"
CUPS_PORT = int(os.environ.get("E2E_CUPS_PORT", "631"))
PAGE_PORT = int(os.environ.get("E2E_PAGE_PORT", "8632"))

# A one-page PDF with no content stream.
PDF = b"""%PDF-1.4
1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj
2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj
3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]>>endobj
trailer<</Root 1 0 R>>
%%EOF
"""


async def _client(session):
    return HomePrintClient("127.0.0.1", CUPS_PORT, QUEUE, False, False, session)


@pytest.mark.asyncio  # pytest-asyncio comes with Home Print's test requirements
async def test_get_printer_attributes_via_cups():
    async with aiohttp.ClientSession() as session:
        attrs = await (await _client(session)).get_printer_attributes()
    assert attrs["printer-uuid"]
    assert "application/pdf" in attrs["document-format-supported"]


@pytest.mark.asyncio
async def test_print_pdf_reaches_virtual_printer():
    async with aiohttp.ClientSession() as session:
        client = await _client(session)
        job = await client.print_job(
            PDF,
            document_format="application/pdf",
            job_name="e2e",
            user_name="e2e",
            options=PrintOptions(),
        )
        for _ in range(60):
            state = (await client.get_job(job.job_id)).state
            if state in ("completed", "aborted", "canceled"):
                break
            await asyncio.sleep(1)
    assert state == "completed"
    spool = subprocess.run(
        [
            "docker",
            "exec",
            os.environ["E2E_CUPS_CONTAINER"],
            "ls",
            "/tmp/virtual-spool",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert spool.stdout.strip()


def test_page_rejects_non_ingress_ip():
    with pytest.raises(urllib.error.HTTPError) as err:
        urllib.request.urlopen(f"http://127.0.0.1:{PAGE_PORT}/", timeout=5)
    assert err.value.code == 403
