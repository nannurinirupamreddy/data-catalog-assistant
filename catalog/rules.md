# Business rules

Fictional rules for the demo catalog. Each rule has a stable id so answers can cite it.

## BR-01 Car identity
A railcar is identified by `car_mark` plus `car_number`. The pair must be unique. `car_id` is only an internal key and must never be shown to customers.

## BR-02 Retirement age
A car must leave interchange service when its age, counted from `railcar.built_date`, reaches `car_type.service_life_years`. Retired cars get `status = RETIRED` and cannot be added to a new lease.

## BR-03 One active lease per car
A car can be on at most one lease at a time. A `lease_line` is active when `off_lease_date` is null. A new lease line for a car is rejected if another active line exists.

## BR-04 Who pays for repairs
On a FULL_SERVICE lease, repairs are billed to the lessor unless the damage was caused by the customer. On a NET lease, `repair_order.bill_to` is always LESSEE.

## BR-05 Monthly rent
Rent for a month is `lease.monthly_rate_usd` times the number of days the car was on lease that month, divided by the days in the month. Partial months are prorated.

## BR-06 Car in shop
A car's `status` is IN_SHOP while it has a `repair_order` with a null `closed_date`. Rent still accrues while the car is in the shop unless the repair is billed to the lessor for more than 30 days.

## BR-07 Tank car qualification
Tank cars (category TANK) need a TANK_QUALIFICATION inspection at least every 10 years. A car with a past-due `next_due_date` cannot be loaded and must be moved to a shop.

## BR-08 Failed inspection
An inspection with `result = FAIL` opens a repair order automatically. The car may not return to service until a later inspection of the same type passes.

## BR-09 Credit tier and deposits
Customers in `credit_tier` C must pay a deposit of two months of rent before any car is delivered.

## BR-10 Disputed invoices
An invoice with `status = DISPUTED` is excluded from overdue reports until the dispute is closed. Disputes must be resolved within 60 days.
