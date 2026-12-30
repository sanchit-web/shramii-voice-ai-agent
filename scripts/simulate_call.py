
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError


API_URL = "http://127.0.0.1:8000/api/v1/workflow/process"


def send_request(payload):
    data = json.dumps(payload).encode("utf-8")

    request = Request(
        API_URL,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urlopen(request, timeout=120) as response:
            result = json.loads(response.read().decode("utf-8"))

            print("\n--- AGENT RESPONSE ---")
            print(json.dumps(result, indent=2, ensure_ascii=False))

    except HTTPError as error:
        print("API error:", error.code)
        print(error.read().decode("utf-8"))

    except URLError as error:
        print("Could not connect to API:", error.reason)


def main():
    print("\n===== SHRAMII VOICE AI AGENT =====")
    print("1. Confirm appointment")
    print("2. Cancel appointment")
    print("3. Reschedule appointment")
    print("4. Invalid keypad input")
    print("5. No answer")
    print("6. Customer message")
    print("7. Ask FAQ")

    choice = input("\nChoose simulation: ").strip()

    customer_id = int(input("Customer ID: "))
    visit_id = int(input("Visit ID: "))

    payload = {
        "customer_id": customer_id,
        "visit_id": visit_id,
    }

    if choice in ["1", "2", "3", "4", "5"]:

        if choice == "5":
            status = "no_answer"
            key = None
        else:
            status = "answered"
            key = {
                "1": "1",
                "2": "2",
                "3": "3",
                "4": "7",
            }[choice]

        payload["call_input"] = {
            "customer_id": customer_id,
            "visit_id": visit_id,
            "status": status,
            "response_key": key,
            "attempt_number": 1,
        }

        # Rescheduling requires additional customer instructions.
        if choice == "3":
            payload["customer_message"] = input(
                "Enter rescheduling instructions: "
            )

    elif choice == "6":
        payload["customer_message"] = input(
            "Enter customer message: "
        )

    elif choice == "7":
        payload["question"] = input(
            "Enter FAQ question: "
        )

    else:
        print("Invalid menu choice.")
        return

    send_request(payload)


if __name__ == "__main__":
    main()
