# Тести для локацій

### Створити план для тестування локацій
POST {{baseurl}}/api/travel-plans
Content-Type: application/json

{
  "title": "Тестовий план",
  "budget": 1000.00
}

HTTP 201
[Asserts]
jsonpath "$.id" != null

### Додати першу локацію (автоматичний order)
POST {{baseurl}}/api/travel-plans/1/locations
Content-Type: application/json

{
  "name": "Paris",
  "description": "Столиця Франції",
  "budget": 500.00,
  "notes": "Book tickets"
}

HTTP 201
[Asserts]
jsonpath "$.id" != null
jsonpath "$.name" == "Paris"
jsonpath "$.order" == 1
jsonpath "$.travel_plan_id" == 1

### Додати другу локацію (автоматичний order)
POST {{baseurl}}/api/travel-plans/1/locations
Content-Type: application/json

{
  "name": "Rome",
  "description": "Столиця Італії",
  "budget": 400.00
}

HTTP 201
[Asserts]
jsonpath "$.order" == 2

### Додати локацію з явним order
POST {{baseurl}}/api/travel-plans/1/locations
Content-Type: application/json

{
  "name": "Madrid",
  "order": 1
}

HTTP 201
[Asserts]
jsonpath "$.order" == 1

### Отримати план з локаціями
GET {{baseurl}}/api/travel-plans/1

HTTP 200
[Asserts]
jsonpath "$.locations" count == 3
jsonpath "$.locations[?(@.order==1)]" count == 1
jsonpath "$.locations[?(@.order==2)]" count == 1
jsonpath "$.locations[?(@.order==3)]" count == 1

### Оновити локацію
PUT {{baseurl}}/api/locations/1?version=1
Content-Type: application/json

{
  "budget": 600.00,
  "notes": "Tickets booked!"
}

HTTP 200
[Asserts]
jsonpath "$.budget" == 600.00
jsonpath "$.notes" == "Tickets booked!"

### Оновити локацію з невірною версією плану (конфлікт)
PUT {{baseurl}}/api/locations/1?version=1
Content-Type: application/json

{
  "notes": "Old notes"
}

HTTP 409
[Asserts]
jsonpath "$.detail" contains "Version conflict"

### Видалити локацію
DELETE {{baseurl}}/api/locations/2

HTTP 204

### Перевірити, що локація видалена
GET {{baseurl}}/api/travel-plans/1

HTTP 200
[Asserts]
jsonpath "$.locations" count == 2


