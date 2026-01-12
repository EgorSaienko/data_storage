/**
 * Spike Testing Example
 * Тестування сплесків - перевірка реакції системи на раптові сплески навантаження
 */

import { check, sleep } from "k6";
import { Rate } from "k6/metrics";
import { ENDPOINTS, DEFAULT_THRESHOLDS } from "../config/endpoints.js";
import {
  createTravelPlan,
  getTravelPlan,
  updateTravelPlan,
} from "../utils/api-client.js";
import { generateTravelPlan } from "../utils/data-generator.js";

// Власна метрика для відстеження втрачених запитів
const lostRequests = new Rate("lost_requests");

// Конфігурація тесту сплесків
export const options = {
  stages: [
    { duration: "2m", target: 50 }, // Нормальне навантаження
    { duration: "30s", target: 1000 }, // Різкий сплеск до 1000 користувачів
    { duration: "3m", target: 1000 }, // Утримання високого навантаження
    { duration: "30s", target: 50 }, // Швидке повернення до норми
    { duration: "2m", target: 50 }, // Стабілізація
    { duration: "30s", target: 2000 }, // Екстремальний сплеск
    { duration: "30s", target: 0 }, // Повне скидання
  ],
  thresholds: {
    ...DEFAULT_THRESHOLDS,
    http_req_duration: ["p(95)<1500"], // Трохи м'якші вимоги для сплесків
    http_req_failed: ["rate<0.1"], // До 10% помилок під час сплесків
    lost_requests: ["rate<0.05"], // Менше 5% втрачених запитів
  },
};

export default function () {
  const startTime = Date.now();

  // Створення плану з таймаутом
  const planData = generateTravelPlan();
  const createResponse = createTravelPlan(planData);

  // Перевірка втрати запиту
  if (!createResponse || createResponse.status === 0) {
    lostRequests.add(1);
    console.error("Request lost during spike");
    return;
  } else {
    lostRequests.add(0);
  }

  check(createResponse, {
    "plan created during spike": (r) => r.status === 201,
    "response time under 2s": (r) => r.timings.duration < 2000,
  });

  if (createResponse.status !== 201) {
    return;
  }

  const plan = JSON.parse(createResponse.body);

  // Швидка серія операцій для імітації реального користувача під час сплеску
  sleep(0.1); // Мінімальна затримка

  // Читання плану
  const getResponse = getTravelPlan(plan.id);
  check(getResponse, {
    "plan retrieved during spike": (r) => r && r.status === 200,
  });

  // Оновлення плану
  if (getResponse && getResponse.status === 200) {
    const currentPlan = JSON.parse(getResponse.body);
    currentPlan.title = `Spike Test Update - ${Date.now()}`;

    const updateResponse = updateTravelPlan(plan.id, currentPlan);
    check(updateResponse, {
      "plan updated during spike": (r) => r && r.status === 200,
    });
  }

  // Логування часу виконання всього сценарію
  const totalTime = Date.now() - startTime;
  if (totalTime > 5000) {
    console.warn(`Slow scenario execution: ${totalTime}ms`);
  }
}

// Розширений звіт для аналізу поведінки під час сплесків
export function handleSummary(data) {
  const spikeAnalysis = {
    timestamp: new Date().toISOString(),
    test_type: "spike",
    peak_vus: data.metrics.vus_max.values.max,
    total_requests: data.metrics.http_reqs.values.count,
    failed_requests: data.metrics.http_req_failed.values.passes,
    lost_requests_rate: data.metrics.lost_requests
      ? data.metrics.lost_requests.values.rate
      : 0,
    response_times: {
      avg: data.metrics.http_req_duration.values.avg,
      median: data.metrics.http_req_duration.values.med,
      p95: data.metrics.http_req_duration.values["p(95)"],
      p99: data.metrics.http_req_duration.values["p(99)"],
      max: data.metrics.http_req_duration.values.max,
    },
    checks_passed: data.metrics.checks.values.passes,
    checks_failed: data.metrics.checks.values.fails,
  };

  return {
    "reports/spike-test-analysis.json": JSON.stringify(spikeAnalysis, null, 2),
    stdout: textSummary(data, { indent: " ", enableColors: true }),
  };
}
