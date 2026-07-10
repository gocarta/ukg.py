import json
import requests


class UKG:
    def __init__(self, host, company, username, password, api_key, token=None):
        self.host = "https://" + host
        self.company = company
        self.username = username
        self.password = password
        self.api_key = api_key
        self.token = token

    def _headers(self):
        return {
            "Accept": "application/json",
            "Authorization": "Bearer " + self.token,
            "Content-Type": "application/json",
        }

    def login(self):
        print("[ukg] login")
        if self.token:
            print("[ukg] already logged in")
            return

        url = self.host + "/ta/rest/v1/login"
        data = {
            "credentials": {
                "company": self.company,
                "username": self.username,
                "password": self.password,
            }
        }
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "api-key": self.api_key,
        }
        response = requests.post(url, headers=headers, json=data)
        data = response.json()
        token = data["token"]
        self.token = token

    def lookup_items(self, url):
        print("[ukg] GET " + url)
        response = requests.get(url, headers=self._headers())
        data = response.json()
        if "items" not in data:
            print(data)
            raise Exception("[ukg] missing items in response")
        items = data["items"]
        return items

    def get_cost_centers(self):
        print("[ukg] getting cost centers")
        # yes, the pipe is required. yes, that's crazy.
        url = f"{self.host}/ta/rest/v2/companies/|{self.company}/config/cost-centers?tree_index=0"
        print("[ukg] GET " + url)

        response = requests.get(url, headers=self._headers())

        data = response.json()

        cost_centers = data["cost_centers"]

        return cost_centers

    def get_employees(self):
        print("[ukg] getting employees")

        # yes, the pipe is required. yes, that's crazy.
        url = f"{self.host}/ta/rest/v2/companies/|{self.company}/employees"
        print("[ukg] GET " + url)

        response = requests.get(url, headers=self._headers())

        data = response.json()

        if "employees" not in data:
            print(data)
            raise Exception("[ukg] 'employees' not in data")

        employees = data["employees"]

        return employees

    def export_employees(self):
        rows = []

        employees = self.get_employees()

        profiles = {
            "accruals": dict([(it["id"], it) for it in self.lookup_accruals()]),
            "holiday": dict([(it["id"], it) for it in self.lookup_holiday_profiles()]),
            "pay_calculations": dict(
                [(it["id"], it) for it in self.lookup_pay_calculation_profiles()]
            ),
            "pay_prep": dict(
                [(it["id"], it) for it in self.lookup_pay_prep_profiles()]
            ),
            "pay_period": dict(
                [(it["id"], it) for it in self.lookup_pay_period_profiles()]
            ),
            "security": dict(
                [(it["id"], it) for it in self.lookup_security_profiles()]
            ),
            "scheduler": dict(
                [(it["id"], it) for it in self.lookup_scheduler_profiles()]
            ),
            "timesheet": dict(
                [(it["id"], it) for it in self.lookup_timesheet_profiles()]
            ),
            "ts_auto_population": dict(
                [
                    (it["id"], it)
                    for it in self.lookup_timesheet_auto_population_profiles()
                ]
            ),
            "work_schedule": dict(
                [(it["id"], it) for it in self.lookup_work_schedule_profiles()]
            ),
        }

        for iemployee, employee in enumerate(employees):
            print("[ukg] iemployee:", iemployee)

            row = {
                "id": employee["id"],
                "employee_id": employee["employee_id"],
                "external_id": employee.get(
                    "external_id", "ERROR: missing external_id"
                ),
                "username": employee["username"],
                "first_name": employee["first_name"],
                "last_name": employee["last_name"],
                "status": employee["status"],
                "dates.hired": employee["dates"]["hired"],
                "dates.started": employee["dates"]["started"],
                "dates.terminated": employee["dates"].get("terminated", None),
            }

            links = employee["_links"]
            url = links["profiles"]
            print("[ukg] GET " + url)
            response = requests.get(url, headers=self._headers())
            data = response.json()

            for key, values in data.items():
                if key not in profiles:
                    continue

                # sort values
                values = sorted(values, key=lambda it: it["effective_from"])

                if len(values) >= 1:
                    lookup_table = profiles[key]
                    id = values[-1]["id"]
                    if id not in lookup_table:
                        row["profiles." + key] = (
                            f"ERROR: id of ({id}) not found in lookup table"
                        )
                    else:
                        row["profiles." + key] = lookup_table[id].get(
                            "display_name", "ERROR: missing display_name"
                        )

            rows.append(row)

        return rows

    # this is the unique primary key id, not the "employee id"
    def get_employee(self, employee_id):
        print(f"[ukg] getting employee")

        # yes, the pipe is required. yes, that's crazy.
        url = (
            f"{self.host}/ta/rest/v2/companies/|{self.company}/employees/{employee_id}"
        )
        print("[ukg] GET " + url)
        response = requests.get(url, headers=self._headers())

        data = response.json()

        return data

    # this is the unique primary key id, not the "employee id"
    def get_employee_pay_info(self, employee_id):
        print(f"[ukg] getting employee pay info")
        # yes, the pipe is required. yes, that's crazy.
        url = f"{self.host}/ta/rest/v2/companies/|{self.company}/employees/{employee_id}/pay-info"
        print("[ukg] GET " + url)

        response = requests.get(url, headers=self._headers())

        data = response.json()

        return data

    # this is the unique primary key id, not the "employee id"
    def get_employee_profiles(self, employee_id):
        print(f"[ukg] getting employee profile")

        # yes, the pipe is required. yes, that's crazy.
        url = f"{self.host}/ta/rest/v2/companies/|{self.company}/employees/{employee_id}/profiles"
        print("[ukg] GET " + url)

        response = requests.get(url, headers=self._headers())

        data = response.json()

        return data

    def lookup_profiles(self, slug):
        print("[ukg] looking up profile")
        url = (
            f"{self.host}/ta/rest/v2/companies/|{self.company}/lookup/profiles/" + slug
        )
        return self.lookup_items(url)

    def lookup_accruals(self):
        return self.lookup_profiles("accruals")

    def lookup_holiday_profiles(self):
        return self.lookup_profiles("holiday-profiles")

    def lookup_pay_calculation_profiles(self):
        return self.lookup_profiles("pay-calc2-profiles")

    def lookup_pay_period_profiles(self):
        return self.lookup_profiles("pay-period-profiles")

    def lookup_pay_prep_profiles(self):
        return self.lookup_profiles("pay-prep-profiles")

    def lookup_scheduler_profiles(self):
        return self.lookup_profiles("scheduler-profiles")

    def lookup_security_profiles(self):
        return self.lookup_profiles("security-profiles")

    def lookup_timesheet_profiles(self):
        return self.lookup_profiles("timesheet-profiles")

    def lookup_timesheet_auto_population_profiles(self):
        return self.lookup_profiles("ts-auto-population-profiles")

    def lookup_work_schedule_profiles(self):
        return self.lookup_profiles("workschedule-profiles")
