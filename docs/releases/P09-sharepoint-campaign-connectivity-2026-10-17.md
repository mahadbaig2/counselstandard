# SharePoint campaign connectivity test

Created `SAK OS Campaign Testing` directly inside the approved Mahad folder, through the CRM's existing Composio Platform connection.

Verified upload, independent listing and retrieval of a synthetic text file and a synthetic inspection PDF. Retrieved bytes matched the originals exactly (82 bytes and 2,459 bytes respectively). No client documents were uploaded. The same connected account and drive configuration were confirmed on Railway.

The test destination is stored in ignored `.env` and Railway using:

- `SHAREPOINT_CAMPAIGN_TEST_FOLDER_ID`
- `SHAREPOINT_CAMPAIGN_TEST_PATH`
- `SHAREPOINT_CAMPAIGN_TEST_PARENT_ID`

The existing environment synchroniser includes these keys. The reproducible test is `python -m scripts.test_sharepoint_campaign --pdf <synthetic-pdf-path>`. Each run creates uniquely named test fixtures and refuses any destination outside the named test folder under Mahad. Signed download URLs are never printed.

Automatic SharePoint filing remains disabled. This verifies the connector and test destination; it does not claim that incoming WhatsApp letters or generated inspection reports are automatically filed. That pipeline still needs to be connected to an approved destination and tested separately.
