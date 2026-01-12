# Тести для планів подорожей

### Створити новий план подорожі
POST {{baseurl}}/api/travel-plans
Content-Type: application/json

{
  "title": "Подорож по Європі",
  "description": "Відвідати найкращі міста Європи",
  "budget": 2000.00
}

HTTP 201
[Asserts]
jsonpath "$.id" != null
jsonpath "$.title" == "Подорож по Європі"
jsonpath "$.version" == 1
! jsonpath "$.locations" != null

### Отримати список планів
GET {{baseurl}}/api/travel-plans

HTTP 200
[Asserts]
jsonpath "$[0].id" != null

### Отримати план за ID
GET {{baseurl}}/api/travel-plans/1

HTTP 200
[Asserts]
jsonpath "$.id" == 1
jsonpath "$.title" == "Подорож по Європі"
jsonpath "$.version" == 1

### Оновити план з правильною версією
PUT {{baseurl}}/api/travel-plans/1
Content-Type: application/json

{
  "title": "Супер подорож по Європі",
  "budget": 2500.00,
  "version": 1
}

HTTP 200
[Asserts]
jsonpath "$.title" == "Супер подорож по Європі"
jsonpath "$.budget" == 2500.00
jsonpath "$.version" == 2

### Спробувати оновити план зі старою версією (конфлікт)
PUT {{baseurl}}/api/travel-plans/1
Content-Type: application/json

{
  "title": "Старий заголовок",
  "version": 1
}

HTTP 409
[Asserts]
jsonpath "$.detail" contains "Version conflict"

### Оновити план з правильною версією після конфлікту
PUT {{baseurl}}/api/travel-plans/1
Content-Type: application/json

{
  "description": "Оновлений опис",
  "version": 2
}

HTTP 200
[Asserts]
jsonpath "$.version" == 3

### Видалити план
DELETE {{baseurl}}/api/travel-plans/1

HTTP 204

### Спробувати отримати видалений план
GET {{baseurl}}/api/travel-plans/1

HTTP 404


