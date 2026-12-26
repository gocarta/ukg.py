# ukg.py
Unofficial UKG Python Client

## install
```sh
pip install ukg
```

## usage
```py
from ukg import UKG

UKG_HOST = se.get("UKG_HOST")
UKG_COMPANY = se.get("UKG_COMPANY")
UKG_USERNAME = se.get("UKG_USERNAME")
UKG_PASSWORD = se.get("UKG_PASSWORD")
UKG_API_KEY = se.get("UKG_API_KEY")

ukg = UKG(
    host=UKG_HOST,
    company=UKG_COMPANY,
    username=UKG_USERNAME,
    password=UKG_PASSWORD,
    api_key=UKG_API_KEY,
)

ukg.login()

results = ukg.export_employees()
```
