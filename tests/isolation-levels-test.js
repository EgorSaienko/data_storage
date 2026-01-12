/**
 * Transaction Isolation Levels Testing
 * Тестування впливу рівнів ізоляції транзакцій на продуктивність
 */

import { check, sleep } from "k6";
import http from "k6/http";
import { SharedArray } from "k6/data";
import { Rate, Trend } from "k6/metrics";
import { ENDPOINTS, DEFAULT_HEADERS } from "../config/endpoints.js";
import { generateTravelPlan } from "../utils/data-generator.js";

// Метрики для різних рівнів ізоляції
const readUncommittedDuration = new Trend(
  "isolation_read_uncommitted_duration"
);
const readCommittedDuration = new Trend("isolation_read_committed_duration");
const repeatableReadDuration = new Trend("isolation_repeatable_read_duration");
const serializableDuration = new Trend("isolation_serializable_duration");

const deadlockRate = new Rate("deadlock_errors");
const serializationFailureRate = new Rate("serialization_failures");

// Рівні ізоляції для тестування
const ISOLATION_LEVELS = [
  "READ UNCOMMITTED",
  "READ COMMITTED",
  "REPEATABLE READ",
  "SERIALIZABLE",
];

// Опції тесту - тестуємо кожен рівень окремо
export const options = {
  scenarios: {
    read_uncommitted: {
      executor: "constant-vus",
      vus: 20,
      duration: "2m",
      startTime: "0s",
      env: { ISOLATION_LEVEL: "READ UNCOMMITTED" },
      tags: { isolation: "read_uncommitted" },
    },
    read_committed: {
      executor: "constant-vus",
      vus: 20,
      duration: "2m",
      startTime: "3m",
      env: { ISOLATION_LEVEL: "READ COMMITTED" },
      tags: { isolation: "read_committed" },
    },
    repeatable_read: {
      executor: "constant-vus",
      vus: 20,
      duration: "2m",
      startTime: "6m",
      env: { ISOLATION_LEVEL: "REPEATABLE READ" },
      tags: { isolation: "repeatable_read" },
    },
    serializable: {
      executor: "constant-vus",
      vus: 20,
      duration: "2m",
      startTime: "9m",
      env: { ISOLATION_LEVEL: "SERIALIZABLE" },
      tags: { isolation: "serializable" },
    },
  },
  thresholds: {
    http_req_duration: ["p(95)<2000"],
    http_req_failed: ["rate<0.1"],
    deadlock_errors: ["rate<0.05"],
    serialization_failures: ["rate<0.1"],
  },
};

// Спільний масив планів для конкурентного доступу
const sharedPlans = new SharedArray("plans", function () {
  const plans = [];
  // Створюємо початкові плани для тестування конкурентного доступу
  for (let i = 0; i < 50; i++) {
    plans.push({
      id: `test-plan-${i}`,
      title: `Shared Plan ${i}`,
      counter: 0,
    });
  }
  return plans;
});

export default function () {
  const isolationLevel = __ENV.ISOLATION_LEVEL || "READ COMMITTED";
  const scenario = __SCENARIO;

  // Вибираємо випадковий план для роботи
  const targetPlan =
    sharedPlans[Math.floor(Math.random() * sharedPlans.length)];

  // Сценарій 1: Конкурентне оновлення (тест на deadlock та serialization failure)
  if (Math.random() < 0.4) {
    const startTime = Date.now();

    // Спроба оновити план з вказаним рівнем ізоляції
    const payload = JSON.stringify({
      ...generateTravelPlan(),
      isolation_level: isolationLevel,
      increment_counter: true, // Сигнал серверу збільшити лічильник
    });

    const response = http.put(
      ENDPOINTS.TRAVEL_PLAN_BY_ID(targetPlan.id),
      payload,
      {
        headers: {
          ...DEFAULT_HEADERS,
          "X-Isolation-Level": isolationLevel,
        },
        tags: {
          operation: "concurrent_update",
          isolation: scenario.name,
        },
      }
    );

    const duration = Date.now() - startTime;

    // Записуємо метрики для відповідного рівня ізоляції
    switch (isolationLevel) {
      case "READ UNCOMMITTED":
        readUncommittedDuration.add(duration);
        break;
      case "READ COMMITTED":
        readCommittedDuration.add(duration);
        break;
      case "REPEATABLE READ":
        repeatableReadDuration.add(duration);
        break;
      case "SERIALIZABLE":
        serializableDuration.add(duration);
        break;
    }

    // Перевіряємо на помилки конкурентності
    if (response.status === 409) {
      // Conflict - можливо deadlock або serialization failure
      const body = JSON.parse(response.body);
      if (body.error && body.error.includes("deadlock")) {
        deadlockRate.add(1);
      } else if (body.error && body.error.includes("serialization")) {
        serializationFailureRate.add(1);
      }
    } else {
      deadlockRate.add(0);
      serializationFailureRate.add(0);
    }

    check(response, {
      "update successful or expected conflict": (r) =>
        r.status === 200 || r.status === 409,
    });
  }

  // Сценарій 2: Phantom reads тест (для REPEATABLE READ та SERIALIZABLE)
  if (Math.random() < 0.3) {
    // Читаємо список планів двічі в одній "транзакції"
    const headers = {
      ...DEFAULT_HEADERS,
      "X-Isolation-Level": isolationLevel,
      "X-Transaction-ID": `${scenario.name}-${__VU}-${__ITER}`,
    };

    // Перше читання
    const firstRead = http.get(ENDPOINTS.TRAVEL_PLANS, {
      headers: { ...headers, "X-Transaction-Step": "1" },
      tags: { operation: "phantom_read_1", isolation: scenario.name },
    });

    // Невелика затримка
    sleep(0.1);

    // Друге читання (в тій же "транзакції")
    const secondRead = http.get(ENDPOINTS.TRAVEL_PLANS, {
      headers: { ...headers, "X-Transaction-Step": "2" },
      tags: { operation: "phantom_read_2", isolation: scenario.name },
    });

    // Порівнюємо результати
    if (firstRead.status === 200 && secondRead.status === 200) {
      const firstCount = JSON.parse(firstRead.body).length;
      const secondCount = JSON.parse(secondRead.body).length;

      check(
        { firstCount, secondCount },
        {
          "no phantom reads": (counts) =>
            counts.firstCount === counts.secondCount,
        }
      );
    }
  }

  // Сценарій 3: Dirty reads тест (для READ UNCOMMITTED)
  if (Math.random() < 0.3) {
    const headers = {
      ...DEFAULT_HEADERS,
      "X-Isolation-Level": isolationLevel,
      "X-Test-Dirty-Read": "true",
    };

    const response = http.get(ENDPOINTS.TRAVEL_PLAN_BY_ID(targetPlan.id), {
      headers,
      tags: { operation: "dirty_read_test", isolation: scenario.name },
    });

    check(response, {
      "read successful": (r) => r.status === 200,
    });
  }

  // Затримка між операціями
  sleep(0.5 + Math.random() * 0.5);
}

// Детальний звіт з порівнянням рівнів ізоляції
export function handleSummary(data) {
  const isolationComparison = {
    timestamp: new Date().toISOString(),
    test_type: "isolation_levels",
    results: {},
  };

  // Збираємо метрики для кожного рівня ізоляції
  const scenarios = [
    "read_uncommitted",
    "read_committed",
    "repeatable_read",
    "serializable",
  ];

  scenarios.forEach((scenario) => {
    const scenarioData =
      data.metrics[`http_req_duration{scenario:${scenario}}`];
    if (scenarioData) {
      isolationComparison.results[scenario] = {
        avg_duration: scenarioData.values.avg,
        p95_duration: scenarioData.values["p(95)"],
        p99_duration: scenarioData.values["p(99)"],
        total_requests: scenarioData.values.count,
      };
    }
  });

  // Додаємо інформацію про помилки конкурентності
  isolationComparison.concurrency_errors = {
    deadlock_rate: data.metrics.deadlock_errors
      ? data.metrics.deadlock_errors.values.rate
      : 0,
    serialization_failure_rate: data.metrics.serialization_failures
      ? data.metrics.serialization_failures.values.rate
      : 0,
  };

  // Рекомендації на основі результатів
  isolationComparison.recommendations =
    generateRecommendations(isolationComparison);

  return {
    "reports/isolation-levels-comparison.json": JSON.stringify(
      isolationComparison,
      null,
      2
    ),
    stdout: textSummary(data, { indent: " ", enableColors: true }),
  };
}

function generateRecommendations(comparison) {
  const recommendations = [];

  // Аналіз продуктивності
  const avgDurations = Object.entries(comparison.results)
    .map(([level, data]) => ({ level, avg: data.avg_duration }))
    .sort((a, b) => a.avg - b.avg);

  recommendations.push(
    `Найшвидший рівень: ${
      avgDurations[0].level
    } (avg: ${avgDurations[0].avg.toFixed(2)}ms)`
  );

  // Аналіз помилок конкурентності
  if (comparison.concurrency_errors.deadlock_rate > 0.01) {
    recommendations.push(
      "Високий рівень deadlock'ів. Розгляньте оптимізацію порядку блокувань."
    );
  }

  if (comparison.concurrency_errors.serialization_failure_rate > 0.05) {
    recommendations.push(
      "Багато serialization failures. Можливо, варто знизити рівень ізоляції або додати retry логіку."
    );
  }

  // Загальні рекомендації
  const readCommittedPerf =
    comparison.results.read_committed?.avg_duration || 0;
  const serializablePerf = comparison.results.serializable?.avg_duration || 0;

  if (serializablePerf > readCommittedPerf * 2) {
    recommendations.push(
      "SERIALIZABLE значно повільніший за READ COMMITTED. Використовуйте його тільки для критичних транзакцій."
    );
  }

  return recommendations;
}
