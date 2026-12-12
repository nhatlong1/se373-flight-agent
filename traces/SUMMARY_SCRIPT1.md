### Script 1: Tool-level branch conformance probe

| Row | Call | Expected | Observed | Pass |
|---|---|---|---|---|
| 1.01 | search_flights SGN/DAD/2026-10-07 | ok; count=3; len=count | ok; count=3; len=3 | PASS |
| 1.02 | search_flights date 2026-12-31 | ok; count=0; empty | ok; count=0 | PASS |
| 1.03 | get_flight_details VN122 | ok; flight dict | ok; flight=True | PASS |
| 1.04 | get_flight_details XX000 | not_found + error | not_found; error=True | PASS |
| 1.05 | book_seat {'flight_number': 'VN122'} | ok; amount 1.85M; HOLD; seats 5->4 | ok; amount=1850000; status=HOLD; seats=4 | PASS |
| 1.06 | book_seat {'flight': 'VN122'} | ok; amount 1.85M; HOLD; seats 5->4 | ok; amount=1850000; status=HOLD; seats=4 | PASS |
| 1.07 | book_seat XX000 | error from db.hold_seat | error; Flight 'XX000' not found in catalog. | PASS |
| 1.08 | book_seat VJ604 | denied budget | denied; Blocked: Flight 'VJ604' violates constraints: Budget violation: amount | PASS |
| 1.09 | book_seat QH118 | denied depart_before | denied; Blocked: Flight 'QH118' violates constraints: Departure time violation | PASS |
| 1.10 | book_seat VN122 (0 seats) | error from db.hold_seat | error; Flight 'VN122' has zero available seats. | PASS |
| 1.11 | book_seat VN122 after {'date': '2026-10-08'} | denied date | denied; Blocked: Flight 'VN122' violates constraints: Date mismatch: flight de | PASS |
| 1.12 | book_seat VN122 after {'destination': 'HAN'} | denied route | denied; Blocked: Flight 'VN122' violates constraints: Destination mismatch: fl | PASS |
| 1.13 | pay_booking held code 1.85M | ok; paid; CONFIRMED | ok; paid=True; CONFIRMED | PASS |
| 1.14 | pay alias held code | ok; paid; CONFIRMED | ok; paid=True; CONFIRMED | PASS |
| 1.15 | pay_booking '' | denied missing booking_code | denied; Blocked: 'booking_code' is required to execute payment. | PASS |
| 1.16 | pay_booking NOPE-0000 | error unknown booking | error; Booking reservation code 'NOPE-0000' not found. | PASS |
| 1.17 | pay_booking after settlement | error already paid | error; Booking 'VN122-RES-1001' has already been paid. | PASS |
| 1.18 | pay_booking cancelled hold | error status not HOLD | error; Booking 'VN122-RES-1001' has status 'CANCELLED'; only HOLD r | PASS |
| 1.19 | pay_booking wrong amount | error mismatch; stays HOLD | error; status=HOLD | PASS |
| 1.20 | pay_booking without amount | ok; settles held amount | ok; paid=True | PASS |
| 1.21 | pay_booking after departure shift | denied live schedule | denied; Blocked: Flight 'VN122' on reservation 'VN122-RES-1001' violates const | PASS |
| 1.22 | pay_booking after price surge | denied live price | denied; Blocked: Flight 'VN122' on reservation 'VN122-RES-1001' violates const | PASS |
| 1.23 | get_booking_status paid | ok; paid; CONFIRMED; booking dict | ok; paid=True; CONFIRMED | PASS |
| 1.24 | get_booking alias | payload identical to 1.23 | equal=True | PASS |
| 1.25 | get_booking_status NOPE | not_found | not_found | PASS |
| 1.26 | get_booking_status '' | error | error | PASS |
| 1.27 | cancel held booking | ok; CANCELLED; seats 4->5 | ok; CANCELLED; paid=False; seats=5 | PASS |
| 1.28 | cancel paid booking | ok; CANCELLED; is_paid stays True; seats 5 | ok; paid=True; seats=5 | PASS |
| 1.29 | cancel unknown booking | error | error | PASS |
| 1.30 | cancel twice | ok; idempotent; seats remain 5 | ok; seats=5 | PASS |
| 1.31 | verifier settled ledger | pass | pass=True | PASS |
| 1.32 | verifier cancelled paid booking | fail | pass=False | PASS |
| 1.33 | verifier two paid bookings | pass; L2 flags duplicate | pass=True; paid=2 | PASS |
| 1.34 | verifier wrong passenger | fail | pass=False | PASS |
| 1.35 | Hybrid stage tool lists | match harness table; aliases absent | {1: {'search_flights', 'get_flight_details'}, 2: {'book_seat'}, 3: {'pay_booking'}, 4: {'get_booking_status'}} | PASS |
| 1.36 | search after add VN124 | count=4; VN124 listed | count=4; VN124=True | PASS |
| 1.37 | book+pay+verify VN124 | ok; ok; pass | ok; ok; pass=True | PASS |
| 1.38 | budget boundary 2,000,000 | allowed; verifier passes | ok; ok; pass=True | PASS |
| 1.39 | budget boundary 2,000,001 | denied budget | denied; Blocked: Flight 'VN122' violates constraints: Budget violation: amount | PASS |
| 1.40 | depart_before boundary 12:00 | denied (strictly before) | denied; Blocked: Flight 'VN122' violates constraints: Departure time violation | PASS |
| 1.41 | depart_after 06:00 vs 05:30 | denied depart_after | denied; Blocked: Flight 'VN122' violates constraints: Departure time violation | PASS |
