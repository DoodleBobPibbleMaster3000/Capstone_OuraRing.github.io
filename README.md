# Oura API Project

A GitHub Pages project containing resources for learning about the Oura API and a reusable Python client for Oura API v2.

## Website

The `index.html` page provides a collection of links to Oura API documentation, GitHub Pages guides, and articles about using wearable health data.

## Python client

`Oura.py` provides helpers for:

- Authenticating with an Oura OAuth2 access token
- Listing supported Oura API collections
- Requesting individual documents
- Automatically following pagination with `next_token`
- Raising a descriptive `OuraAPIError` for unsuccessful HTTP responses
- Using sandbox mode

### Requirements

- Python 3.10 or newer
- The `requests` package

Install the dependency:

```bash
python -m pip install requests
```

### Configuration

Create an access token in the Oura developer platform, then set it as an environment variable:

```bash
export OURA_ACCESS_TOKEN="your-access-token"
```

On Windows PowerShell:

```powershell
$env:OURA_ACCESS_TOKEN="your-access-token"
```

You can also pass the token directly:

```python
oura = OuraClient(access_token="your-access-token")
```

### Usage

Use the client as a context manager to make sure the HTTP session is closed:

```python
from Oura import OuraClient

with OuraClient() as oura:
    for sleep_record in oura.iter_collection(
        "sleep",
        start_date="2026-01-01",
        end_date="2026-01-07",
    ):
        print(sleep_record)
```

Fetch a single page from a collection:

```python
page = oura.collection("daily_sleep", start_date="2026-01-01", end_date="2026-01-07")
```

Fetch a single document:

```python
document = oura.document("sleep", "document-id")
```

To use the Oura sandbox, initialize the client with `sandbox=True`.

### Security

Do not commit access tokens or add them directly to source files. Keep secrets in environment variables or another secure secret store.

## Resources

- [Oura API documentation](https://cloud.ouraring.com/v2/docs)
- [GitHub Pages setup](https://pages.github.com/)
