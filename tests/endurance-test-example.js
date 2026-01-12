/**
 * Endurance/Soak Testing Example
 * Тестування витривалості - перевірка стабільності системи при тривалому навантаженні
 */

import { check, sleep } from "k6";
import { Counter, Trend } from "k6/metrics";
import { ENDPOINTS, DEFAULT_THRESHOLDS } from "../config/endpoints.js";
import {
  createTravelPlan,
  getTravelPlan,
  updateTravelPlan,
  deleteTravelPlan,
  getAllTravelPlans,
} from "../utils/api-client.js";
import { generateTravelPlan } from "../utils/data-generator.js";

// Власні метрики для відстеження деградації
const memoryLeakIndicator = new Counter("potential_memory_leaks");
const responseTimeDegradation = new Trend("response_time_degradation");

// Зберігаємо початкові показники для порівняння
let baselineResponseTime = null;
let checkpointTime = Date.now();

// Конфігурація тесту витривалості (30 хвилин для лабораторної)
export const options = {
  stages: [
    { duration: "2m", target: 50 }, // Наростання до робочого навантаження
    { duration: "30m", target: 50 }, // Тривале навантаження (в реальності 8+ годин)
    { duration: "2m", target: 0 }, // Зниження
  ],
  thresholds: {
    ...DEFAULT_THRESHOLDS,
    http_req_duration: [
      "p(95)<1000", // Базова вимога
      "avg<500", // Середній час має залишатися стабільним
    ],
    http_req_failed: ["rate<0.01"], // Строгіша вимога для тривалого тесту
    potential_memory_leaks: ["count<10"], // Максимум 10 підозр на витоки
  },
};

// Масив для зберігання створених планів (імітація накопичення даних)
const activePlans = [];

export default function () {
  const iteration = __ITER;
  const currentTime = Date.now();

  // Кожні 5 хвилин робимо checkpoint для порівняння продуктивності
  if (currentTime - checkpointTime > 300000) {
    // 5 хвилин
    console.log(`Checkpoint at iteration ${iteration}`);
    checkpointTime = currentTime;
  }

  // Основний сценарій користувача
  const scenario = Math.random();

  if (scenario < 0.3) {
    // Сценарій 1: Створення нового плану
    const planData = generateTravelPlan();
    const response = createTravelPlan(planData);

    if (response && response.status === 201) {
      const plan = JSON.parse(response.body);
      activePlans.push(plan.id);

      // Обмежуємо кількість активних планів для уникнення переповнення пам'яті
      if (activePlans.length > 100) {
        activePlans.shift();
      }
    }

    // Встановлюємо baseline на початку тесту
    if (!baselineResponseTime && response) {
      baselineResponseTime = response.timings.duration;
    }

    // Перевіряємо деградацію
    if (baselineResponseTime && response) {
      const degradation =
        (response.timings.duration - baselineResponseTime) /
        baselineResponseTime;
      responseTimeDegradation.add(degradation);

      // Якщо час відповіді збільшився більш ніж на 50%, це може вказувати на проблему
      if (degradation > 0.5) {
        memoryLeakIndicator.add(1);
        console.warn(
          `Performance degradation detected: ${(degradation * 100).toFixed(
            2
          )}% increase`
        );
      }
    }
  } else if (scenario < 0.6) {
    // Сценарій 2: Читання існуючих планів
    if (activePlans.length > 0) {
      const randomPlanId =
        activePlans[Math.floor(Math.random() * activePlans.length)];
      const response = getTravelPlan(randomPlanId);

      check(response, {
        "plan retrieved in endurance test": (r) => r.status === 200,
        "no timeout errors": (r) => r.status !== 0,
      });
    }
  } else if (scenario < 0.8) {
    // Сценарій 3: Оновлення планів
    if (activePlans.length > 0) {
      const randomPlanId =
        activePlans[Math.floor(Math.random() * activePlans.length)];
      const getResponse = getTravelPlan(randomPlanId);

      if (getResponse && getResponse.status === 200) {
        const plan = JSON.parse(getResponse.body);
        plan.description = `Endurance test update at ${new Date().toISOString()}`;

        const updateResponse = updateTravelPlan(randomPlanId, plan);
        check(updateResponse, {
          "plan updated in endurance test": (r) => r.status === 200,
        });
      }
    }
  } else {
    // Сценарій 4: Отримання списку всіх планів
    const response = getAllTravelPlans();

    check(response, {
      "list retrieved in endurance test": (r) => r.status === 200,
      "response time stable": (r) => r.timings.duration < 2000,
    });
  }

  // Періодично видаляємо старі плани для імітації реального використання
  if (iteration % 100 === 0 && activePlans.length > 50) {
    const planToDelete = activePlans.shift();
    deleteTravelPlan(planToDelete);
  }

  // Реалістична затримка між діями
  sleep(1 + Math.random() * 2);
}

// Детальний звіт для аналізу тривалого тестування
export function handleSummary(data) {
  const enduranceReport = {
    timestamp: new Date().toISOString(),
    test_type: "endurance",
    duration_minutes: 30,
    total_iterations: data.metrics.iterations.values.count,
    total_requests: data.metrics.http_reqs.values.count,
    performance_metrics: {
      start_response_time: baselineResponseTime,
      final_avg_response_time: data.metrics.http_req_duration.values.avg,
      degradation_indicators: data.metrics.potential_memory_leaks
        ? data.metrics.potential_memory_leaks.values.count
        : 0,
      response_times: {
        min: data.metrics.http_req_duration.values.min,
        avg: data.metrics.http_req_duration.values.avg,
        med: data.metrics.http_req_duration.values.med,
        p95: data.metrics.http_req_duration.values["p(95)"],
        p99: data.metrics.http_req_duration.values["p(99)"],
        max: data.metrics.http_req_duration.values.max,
      },
    },
    stability_metrics: {
      error_rate: data.metrics.http_req_failed.values.rate,
      checks_passed_rate: data.metrics.checks.values.rate,
      total_data_sent: `${(
        data.metrics.data_sent.values.count /
        1024 /
        1024
      ).toFixed(2)} MB`,
      total_data_received: `${(
        data.metrics.data_received.values.count /
        1024 /
        1024
      ).toFixed(2)} MB`,
    },
  };

  // Аналіз стабільності
  if (enduranceReport.performance_metrics.degradation_indicators > 5) {
    enduranceReport.warnings = [
      "Potential memory leak or performance degradation detected",
    ];
  }

  return {
    "reports/endurance-test-report.json": JSON.stringify(
      enduranceReport,
      null,
      2
    ),
    stdout: textSummary(data, { indent: " ", enableColors: true }),
  };
}
