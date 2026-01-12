# Health check тест

### Перевірка доступності сервісу
GET {{baseurl}}/health

HTTP 200
[Asserts]
jsonpath "$.status" == "healthy"
jsonpath "$.service" == "TravelerAPI"


