import calendar
from datetime import datetime, date, timedelta
import json
import requests
from time import sleep


def split_by_month(start_date, end_date):
    start = datetime.strptime(start_date, "%Y-%m-%d").date()
    end = datetime.strptime(end_date, "%Y-%m-%d").date()

    ranges = []
    current = start

    while current <= end:
        last_day = calendar.monthrange(current.year, current.month)[1]
        month_end = date(current.year, current.month, last_day)

        range_end = min(month_end, end)

        ranges.append(
            (
                current.strftime("%Y-%m-%d"),
                range_end.strftime("%Y-%m-%d"),
            )
        )

        current = range_end + timedelta(days=1)

    return ranges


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
        response.raise_for_status()
        data = response.json()
        token = data["token"]
        self.token = token

    def lookup_items(self, url):
        print("[ukg] GET " + url)
        response = requests.get(url, headers=self._headers())
        data = response.json()
        if "items" not in data:
            print("[ukg]", data)
            raise Exception("[ukg] missing items in response")
        items = data["items"]
        return items

    def get_cost_center_lists(self):
        print("[ukg] getting cost center lists")

        # yes, the pipe is required. yes, that's crazy.
        url = f"{self.host}/ta/rest/v2/companies/|{self.company}/config/cost-centers/lists"
        print("[ukg] GET " + url)

        response = requests.get(url, headers=self._headers())

        data = response.json()

        if "cost_center_lists" not in data:
            raise Exception("[ukg] cost_center_lists missing in response data")

        return data["cost_center_lists"]

    def get_cost_centers(self, tree_index=0):
        print("[ukg] getting cost centers")

        if tree_index is None:
            raise Exception("[ukg] missing tree_index")

        # yes, the pipe is required. yes, that's crazy.
        url = f"{self.host}/ta/rest/v2/companies/|{self.company}/config/cost-centers?tree_index={tree_index}"
        print("[ukg] GET " + url)

        response = requests.get(url, headers=self._headers())

        data = response.json()

        if "cost_centers" not in data:
            print("[ukg]", data)
            raise Exception("[ukg] cost_centers missing from response data")

        cost_centers = data["cost_centers"]

        return cost_centers

    # gets all the tree index numbers that are actively being used
    def get_tree_indices(self):
        tree_indices = set()
        for cost_center in self.get_cost_center_lists():
            tree_indices.add(cost_center["tree_index"])

        results = list(sorted(list(tree_indices)))

        return results

    def get_all_cost_centers(self):
        tree_indices = self.get_tree_indices()
        results = []
        for tree_index in tree_indices:
            cost_centers = self.get_cost_centers(tree_index=tree_index)
            for cost_center in cost_centers:
                cost_center["tree_index"] = tree_index
                results.append(cost_center)
        return results

    def get_employees(self):
        print("[ukg] getting employees")

        # yes, the pipe is required. yes, that's crazy.
        url = f"{self.host}/ta/rest/v2/companies/|{self.company}/employees"
        print("[ukg] GET " + url)

        response = requests.get(url, headers=self._headers())

        data = response.json()

        if "employees" not in data:
            print("[ukg]", data)
            raise Exception("[ukg] 'employees' not in data")

        employees = data["employees"]

        return employees

    def get_time_entry_sets(self, start_date, end_date):
        print(f"[ukg] getting time entry sets from {start_date} to {end_date}")

        # yes, the pipe is required. yes, that's crazy.
        url = f"{self.host}/ta/rest/v2/companies/|{self.company}/time-entries"
        print("[ukg] GET " + url)

        params = {"start_date": start_date, "end_date": end_date}
        response = requests.get(url, headers=self._headers(), params=params)

        data = response.json()

        if "time_entry_sets" not in data:
            print("[ukg]", data)
            raise Exception("[ukg] 'time_entry_sets' not in data")

        return data["time_entry_sets"]

    def get_time_offs(self):
        print("[ukg] getting time_offs")

        # yes, the pipe is required. yes, that's crazy.
        url = f"{self.host}/ta/rest/v1/company/timeoffs"
        print("[ukg] GET " + url)

        params = {
            "company": self.company,
        }

        response = requests.get(url, headers=self._headers(), params=params)

        data = response.json()

        if "time_offs" not in data:
            print("[ukg]", data)
            raise Exception("[ukg] 'time_offs' not in data")

        return data["time_offs"]

    def export_time_entries(self, start_date, end_date=None):

        employees = self.get_employees()
        employees_by_id = dict([(employee["id"], employee) for employee in employees])

        all_cost_centers = self.get_all_cost_centers()
        all_cost_centers_lookup = dict(
            [
                ((cost_center["tree_index"], cost_center["id"]), cost_center)
                for cost_center in all_cost_centers
            ]
        )

        time_offs = self.get_time_offs()
        time_offs_by_id = dict([(time_off["id"], time_off) for time_off in time_offs])

        if not start_date:
            pass
        if not end_date:
            print("[ukg] using current date as end_date")
            end_date = datetime.now().date().strftime("%Y-%m-%d")

        start_datetime = datetime.strptime(start_date, "%Y-%m-%d")
        end_datetime = datetime.strptime(end_date, "%Y-%m-%d")

        # UKG doesn't let you request more than 31 days at a time,
        # so we break things up by month when requesting more than 31 days
        if (end_datetime - start_datetime).days <= 31:
            time_pairs = [(start_date, end_date)]
        else:
            time_pairs = split_by_month(start_date, end_date)

        results = []

        for start_date, end_date in time_pairs:
            print(f"[ukg] there are {len(results)} rows so far")
            print("[ukg] sleeping for 2 seconds")
            sleep(2)
            time_entry_sets = self.get_time_entry_sets(
                start_date=start_date, end_date=end_date
            )

            for time_entry_set in time_entry_sets:
                employee = time_entry_set["employee"]
                employee_account_id = employee["account_id"]
                employee_record = employees_by_id[employee_account_id]

                time_entry_set_start_date = time_entry_set["start_date"]
                time_entry_set_end_date = time_entry_set["end_date"]

                for time_entry in time_entry_set["time_entries"]:
                    time_entry_cost_centers = time_entry.get("cost_centers", [])
                    time_entry_cost_centers_names = []
                    for cost_center in time_entry_cost_centers:
                        cost_center_tree_index = cost_center["index"]
                        cost_center_id = cost_center["value"]["id"]
                        cost_center_lookup_key = (
                            cost_center_tree_index,
                            cost_center_id,
                        )
                        cost_center_name = all_cost_centers_lookup[
                            cost_center_lookup_key
                        ]["name"]
                        time_entry_cost_centers_names.append(cost_center_name)
                    time_entry_cost_centers_names = ",".join(
                        time_entry_cost_centers_names
                    )

                    if time_entry.get("custom_fields"):
                        print("custom_fields:", time_entry.get("custom_fields"))

                    row = {
                        "employee.account_id": employee_account_id,
                        "employee.employee_id": employee_record["employee_id"],
                        "employee.external_id": employee_record.get("external_id"),
                        "employee.username": employee_record["username"],
                        "employee.first_name": employee_record["first_name"],
                        "employee.last_name": employee_record["last_name"],
                        "employee.status": employee_record["status"],
                        "time_entry_set_start_date": time_entry_set_start_date,
                        "time_entry_set_end_date": time_entry_set_end_date,
                        "id": time_entry["id"],
                        "date": time_entry["date"],
                        "type": time_entry["type"],
                        "start_time": time_entry.get("start_time"),
                        "end_time": time_entry.get("end_time"),
                        "total": time_entry.get("total"),
                        "time_off.id": time_entry.get("time_off", {}).get("id"),
                        "time_off.name": time_offs_by_id.get(
                            time_entry.get("time_off", {}).get("id"), {}
                        ).get("name"),
                        "pay_category.id": time_entry.get("pay_category", {}).get("id"),
                        "premium_shift.id": time_entry.get("premium_shift", {}).get(
                            "id"
                        ),
                        # convert to human readable form
                        "cost_centers.names": time_entry_cost_centers_names,
                        "custom_fields": time_entry.get("custom_fields"),
                        "custom_decimal": time_entry.get("custom_decimal"),
                        "approval_status": time_entry["approval_status"],
                        "is_raw": time_entry["is_raw"],
                        "is_calc": time_entry["is_calc"],
                        "calc_start_time": time_entry.get("calc_start_time"),
                        "calc_end_time": time_entry.get("calc_end_time"),
                        "calc_total": time_entry.get(
                            "calc_total"
                        ),  # total calculated time in milliseconds
                        "calc_pay_category.id": time_entry.get(
                            "calc_pay_category", {}
                        ).get("id"),
                        "calc_premium_shift.id": time_entry.get(
                            "calc_premium_shift", {}
                        ).get("id"),
                        "piecework": time_entry.get("piecework"),
                        "amount": time_entry.get("amount"),
                    }
                    results.append(row)

        return results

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

    def lookup_time_off_planning_profiles(self):
        return self.lookup_profiles("time-off-planning-profiles")

    def lookup_timesheet_profiles(self):
        return self.lookup_profiles("timesheet-profiles")

    def lookup_timesheet_auto_population_profiles(self):
        return self.lookup_profiles("ts-auto-population-profiles")

    def lookup_work_schedule_profiles(self):
        return self.lookup_profiles("workschedule-profiles")
