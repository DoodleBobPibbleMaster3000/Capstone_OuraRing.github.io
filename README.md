# Oura API Project

A GitHub Pages project containing a three-page Oura health dashboard and a reusable Python client for Oura API v2.

## Pages

- `index.html` displays sleep, activity, and readiness data in a selected date range.
- `privacy.html` describes the project's data handling.
- `terms.html` describes the project's terms of use.

GitHub Pages serves the HTML files as a static site. Because GitHub Pages cannot execute Python or protect API credentials, Oura API requests run through `app.py` on a Python server.

## Python backend

`Oura.py` provides helpers for:

- Authenticating with an Oura OAuth2 access token
- Listing supported Oura API collections
- Requesting individual documents
- Automatically following pagination with `next_token`
- Raising a descriptive `OuraAPIError` for unsuccessful HTTP responses
- Using sandbox mode

## Requirements

- Python 3.10 or newer
- Flask and the Oura client dependencies

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

## Configuration

Create an access token in the Oura developer platform, then set it only on the server:

```bash
export OURA_ACCESS_TOKEN="your-access-token"
python app.py
```

On Windows PowerShell:

```powershell
$env:OURA_ACCESS_TOKEN="your-access-token"
python app.py
```

Open `http://127.0.0.1:5000/`. Do not place the access token in HTML or JavaScript.

The backend currently exposes:

- `/api/oura/daily_sleep`
- `/api/oura/daily_activity`
- `/api/oura/daily_readiness`
- `/api/oura/daily_spo2`
- `/api/oura/daily_stress`

Each route accepts `start_date` and `end_date` query parameters in `YYYY-MM-DD` format.

## Security

Do not commit access tokens or add them directly to source files. Keep secrets in environment variables or another secure secret store. Deploy behind HTTPS and restrict server access as appropriate before making the application public.

## Resources

- [Oura API documentation](https://cloud.ouraring.com/v2/docs)
- [GitHub Pages setup](https://pages.github.com/)
