# Тести для конкурентних оновлень

### Створити план для тестування конкурентних оновлень
POST {{baseurl}}/api/travel-plans
Content-Type: application/json

{
  "title": "План для конкурентних тестів",
  "budget": 2000.00
}

HTTP 201
[Asserts]
jsonpath "$.version" == 1

### Отримати план (User A читає)
GET {{baseurl}}/api/travel-plans/1

HTTP 200
[Asserts]
jsonpath "$.version" == 1
jsonpath "$.budget" == 2000.00

### User A оновлює budget
PUT {{baseurl}}/api/travel-plans/1
Content-Type: application/json

{
  "budget": 2500.00,
  "version": 1
}

HTTP 200
[Asserts]
jsonpath "$.budget" == 2500.00
jsonpath "$.version" == 2

### User B намагається оновити зі старою версією (втрата даних запобігається)
PUT {{baseurl}}/api/travel-plans/1
Content-Type: application/json

{
  "title": "Супер Європа",
  "version": 1
}

HTTP 409
[Asserts]
jsonpath "$.detail" contains "Version conflict"

### User B отримує актуальну версію та оновлює
GET {{baseurl}}/api/travel-plans/1

HTTP 200
[Asserts]
jsonpath "$.version" == 2

PUT {{baseurl}}/api/travel-plans/1
Content-Type: application/json

{
  "title": "Супер Європа",
  "version": 2
}

HTTP 200
[Asserts]
jsonpath "$.title" == "Супер Європа"
jsonpath "$.budget" == 2500.00
jsonpath "$.version" == 3


