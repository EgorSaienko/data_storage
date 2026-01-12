/**
 * Stress Testing Example
 * Стрес-тестування - визначення меж системи та точки відмови
 */

import { check, sleep } from "k6";
import { ENDPOINTS, STRESS_THRESHOLDS } from "../config/endpoints.js";
import {
  createTravelPlan,
  getTravelPlan,
  getAllTravelPlans,
} from "../utils/api-client.js";
import { generateTravelPlan } from "../utils/data-generator.js";

// Конфігурація стрес-тесту
export const options = {
  stages: [
    { duration: "2m", target: 100 }, // Наростання до 100 користувачів
    { duration: "2m", target: 200 }, // Наростання до 200 користувачів
    { duration: "2m", target: 400 }, // Наростання до 400 користувачів
    { duration: "2m", target: 600 }, // Критичне навантаження - 600 користувачів
    { duration: "2m", target: 800 }, // Екстремальне навантаження - 800 користувачів
    { duration: "10m", target: 0 }, // Зниження до 0 для перевірки відновлення
  ],
  thresholds: {
    ...STRESS_THRESHOLDS,
    http_req_duration: ["p(95)<2000", "p(99)<5000"], // Більш м'які вимоги для стрес-тесту
    http_req_failed: ["rate<0.1"], // До 10% помилок допустимо
  },
};

export default function () {
  // Сценарій 1: Інтенсивне створення планів
  if (Math.random() < 0.3) {
    const planData = generateTravelPlan();
    const response = createTravelPlan(planData);

    check(response, {
      "plan created under stress": (r) => r && r.status === 201,
    });
  }

  // Сценарій 2: Масове читання
  if (Math.random() < 0.5) {
    const response = getAllTravelPlans();

    check(response, {
      "plans list retrieved under stress": (r) => r && r.status === 200,
      "response time acceptable": (r) => r && r.timings.duration < 3000,
    });
  }

  // Сценарій 3: Читання випадкових планів
  if (Math.random() < 0.2) {
    // Генеруємо випадковий UUID для тестування 404 помилок
    const randomId = `${Math.random()
      .toString(36)
      .substring(7)}-0000-0000-0000-000000000000`;
    const response = getTravelPlan(randomId);

    check(response, {
      "handles 404 correctly": (r) =>
        r && (r.status === 404 || r.status === 200),
    });
  }

  // Мінімальна затримка для імітації реального навантаження
  sleep(0.1 + Math.random() * 0.5);
}

// Функція для збору метрик під час тесту
export function handleSummary(data) {
  const summary = {
    timestamp: new Date().toISOString(),
    test_type: "stress",
    max_vus: data.metrics.vus_max.values.max,
    total_requests: data.metrics.http_reqs.values.count,
    failed_requests: data.metrics.http_req_failed.values.passes,
    avg_response_time: data.metrics.http_req_duration.values.avg,
    p95_response_time: data.metrics.http_req_duration.values["p(95)"],
    p99_response_time: data.metrics.http_req_duration.values["p(99)"],
  };

  return {
    "reports/stress-test-summary.json": JSON.stringify(summary, null, 2),
    stdout: textSummary(data, { indent: " ", enableColors: true }),
  };
}
