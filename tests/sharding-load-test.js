/**
 * k6 Load Test для шардованої архітектури
 * 
 * Тестує продуктивність API з 16 шардами PostgreSQL
 * 
 * Запуск:
 *   k6 run tests/sharding-load-test.js
 *   k6 run --vus 10 --duration 30s tests/sharding-load-test.js
 */

import http from 'k6/http';
import { check, sleep } from 'k6';
import { Rate, Counter, Trend } from 'k6/metrics';

// Метрики
const errorRate = new Rate('errors');
const createdPlans = new Counter('created_plans');
const createdLocations = new Counter('created_locations');
const responseTime = new Trend('response_time');

// Конфігурація
const BASE_URL = __ENV.BASE_URL || 'http://localhost:4567';

export const options = {
    scenarios: {
        // Сценарій 1: Рівномірне навантаження на створення
        create_load: {
            executor: 'constant-vus',
            vus: 5,
            duration: '30s',
            exec: 'createPlanWithLocations',
            tags: { scenario: 'create' }
        },
        // Сценарій 2: Читання всіх планів (дорога операція через шарди)
        read_all_load: {
            executor: 'constant-vus',
            vus: 2,
            duration: '30s',
            exec: 'readAllPlans',
            startTime: '10s',
            tags: { scenario: 'read_all' }
        },
        // Сценарій 3: Читання конкретного плану (швидко - один шард)
        read_single_load: {
            executor: 'constant-vus',
            vus: 3,
            duration: '30s',
            exec: 'readSinglePlan',
            startTime: '15s',
            tags: { scenario: 'read_single' }
        }
    },
    thresholds: {
        http_req_duration: ['p(95)<500'],  // 95% запитів < 500ms
        errors: ['rate<0.1'],               // Менше 10% помилок
    }
};

// Зберігаємо створені ID для подальших тестів
const createdPlanIds = [];

/**
 * Створює план з локаціями
 */
export function createPlanWithLocations() {
    const planData = {
        title: `Test Plan ${Date.now()}`,
        description: 'Performance test plan for sharding',
        budget: Math.random() * 10000
    };

    // Створюємо план
    const createRes = http.post(
        `${BASE_URL}/api/travel-plans`,
        JSON.stringify(planData),
        { headers: { 'Content-Type': 'application/json' } }
    );

    const createSuccess = check(createRes, {
        'plan created': (r) => r.status === 201,
        'plan has id': (r) => r.json('id') !== undefined,
        'plan has shard': (r) => r.json('shard') !== undefined
    });

    errorRate.add(!createSuccess);
    responseTime.add(createRes.timings.duration);

    if (createSuccess) {
        createdPlans.add(1);
        const planId = createRes.json('id');
        const shard = createRes.json('shard');
        
        // Зберігаємо ID для подальших тестів
        if (createdPlanIds.length < 100) {
            createdPlanIds.push(planId);
        }

        // Додаємо 2-3 локації
        const numLocations = Math.floor(Math.random() * 2) + 2;
        for (let i = 0; i < numLocations; i++) {
            const locationData = {
                name: `Location ${i + 1}`,
                description: `Test location ${i + 1}`,
                budget: Math.random() * 1000,
                order: i + 1
            };

            const locRes = http.post(
                `${BASE_URL}/api/travel-plans/${planId}/locations`,
                JSON.stringify(locationData),
                { headers: { 'Content-Type': 'application/json' } }
            );

            const locSuccess = check(locRes, {
                'location created': (r) => r.status === 201
            });

            if (locSuccess) {
                createdLocations.add(1);
            }
            errorRate.add(!locSuccess);
        }
    }

    sleep(0.5);
}

/**
 * Читає всі плани (запит до всіх 16 шардів)
 */
export function readAllPlans() {
    const res = http.get(`${BASE_URL}/api/travel-plans?limit=50`);

    const success = check(res, {
        'read all status 200': (r) => r.status === 200,
        'response is array': (r) => Array.isArray(r.json())
    });

    errorRate.add(!success);
    responseTime.add(res.timings.duration);

    sleep(1);
}

/**
 * Читає конкретний план (запит до одного шарду)
 */
export function readSinglePlan() {
    if (createdPlanIds.length === 0) {
        // Якщо ще немає планів - створюємо
        createPlanWithLocations();
        return;
    }

    // Вибираємо випадковий план
    const planId = createdPlanIds[Math.floor(Math.random() * createdPlanIds.length)];

    const res = http.get(`${BASE_URL}/api/travel-plans/${planId}`);

    const success = check(res, {
        'read single status 200': (r) => r.status === 200,
        'plan has locations': (r) => r.json('locations') !== undefined
    });

    errorRate.add(!success);
    responseTime.add(res.timings.duration);

    sleep(0.3);
}

/**
 * Перевірка шардів
 */
export function checkShards() {
    const res = http.get(`${BASE_URL}/api/travel-plans/shards`);

    check(res, {
        'shards info available': (r) => r.status === 200,
        'has 16 shards': (r) => r.json('total_shards') === 16
    });
}

/**
 * Звіт після завершення тестів
 */
export function handleSummary(data) {
    const summary = {
        'Total requests': data.metrics.http_reqs.values.count,
        'Request rate': `${data.metrics.http_reqs.values.rate.toFixed(2)}/s`,
        'Avg response time': `${data.metrics.http_req_duration.values.avg.toFixed(2)}ms`,
        'P95 response time': `${data.metrics.http_req_duration.values['p(95)'].toFixed(2)}ms`,
        'Error rate': `${(data.metrics.errors.values.rate * 100).toFixed(2)}%`,
        'Plans created': data.metrics.created_plans ? data.metrics.created_plans.values.count : 0,
        'Locations created': data.metrics.created_locations ? data.metrics.created_locations.values.count : 0
    };

    console.log('\n========== SHARDING LOAD TEST RESULTS ==========');
    for (const [key, value] of Object.entries(summary)) {
        console.log(`${key}: ${value}`);
    }
    console.log('=================================================\n');

    return {
        'reports/sharding-load-test-results.json': JSON.stringify(data, null, 2)
    };
}
