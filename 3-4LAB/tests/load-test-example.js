/**
 * Load Testing Example
 * Навантажувальне тестування - перевірка системи під очікуваним навантаженням
 */

import { check, sleep } from "k6";
import {
  ENDPOINTS,
  DEFAULT_THRESHOLDS,
  THINK_TIME,
} from "../config/endpoints.js";
import {
  createTravelPlan,
  getTravelPlan,
  updateTravelPlan,
  deleteTravelPlan,
} from "../utils/api-client.js";
import { generateTravelPlan } from "../utils/data-generator.js";

// Конфігурація навантажувального тесту
export const options = {
  stages: [
    { duration: "5m", target: 100 }, // Наростання до 100 користувачів за 5 хвилин
    { duration: "10m", target: 100 }, // Утримання 100 користувачів протягом 10 хвилин
    { duration: "5m", target: 0 }, // Зниження до 0 користувачів за 5 хвилин
  ],
  thresholds: {
    ...DEFAULT_THRESHOLDS,
    http_req_duration: ["p(95)<1000"], // 95% запитів повинні виконуватися швидше 1 секунди
    http_req_failed: ["rate<0.05"], // Менше 5% помилок
  },
};

export default function () {
  // Створення нового плану подорожі
  const planData = generateTravelPlan();
  const createResponse = createTravelPlan(planData);

  if (!createResponse || !createResponse.body) {
    console.error("Failed to create travel plan");
    return;
  }

  const plan = JSON.parse(createResponse.body);

  // Думаємо перед наступною дією (імітація реального користувача)
  sleep(Math.random() * (THINK_TIME.MAX - THINK_TIME.MIN) + THINK_TIME.MIN);

  // Читання створеного плану
  const getResponse = getTravelPlan(plan.id);
  check(getResponse, {
    "plan retrieved successfully": (r) => r.status === 200,
  });

  sleep(Math.random() * (THINK_TIME.MAX - THINK_TIME.MIN) + THINK_TIME.MIN);

  // Оновлення плану
  const updatedData = {
    ...plan,
    title: `Updated: ${plan.title}`,
    description: `Modified at ${new Date().toISOString()}`,
  };

  const updateResponse = updateTravelPlan(plan.id, updatedData);
  check(updateResponse, {
    "plan updated successfully": (r) => r.status === 200,
  });

  sleep(Math.random() * (THINK_TIME.MAX - THINK_TIME.MIN) + THINK_TIME.MIN);

  // Видалення плану
  const deleteResponse = deleteTravelPlan(plan.id);
  check(deleteResponse, {
    "plan deleted successfully": (r) => r.status === 204,
  });
}

// Функція для виводу підсумків після тесту
export function handleSummary(data) {
  return {
    "reports/load-test-summary.json": JSON.stringify(data, null, 2),
    stdout: textSummary(data, { indent: " ", enableColors: true }),
  };
}
