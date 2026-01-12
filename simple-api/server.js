const express = require("express");
const { v4: uuidv4 } = require("uuid");
const app = express();

// Middleware
app.use(express.json());
app.use((req, res, next) => {
  res.header("Access-Control-Allow-Origin", "*");
  res.header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE");
  res.header("Access-Control-Allow-Headers", "Content-Type");
  next();
});

// In-memory storage
const travelPlans = new Map();
const locations = new Map();

// Health check
app.get("/health", (req, res) => {
  res.json({ status: "healthy", service: "TravelerAPI" });
});

// Travel Plans endpoints
app.get("/api/travel-plans", (req, res) => {
  const plans = Array.from(travelPlans.values());
  res.json(plans);
});

app.post("/api/travel-plans", (req, res) => {
  const plan = {
    id: uuidv4(),
    title: req.body.title || "New Travel Plan",
    description: req.body.description || "",
    start_date: req.body.start_date || new Date().toISOString().split("T")[0],
    end_date: req.body.end_date || new Date().toISOString().split("T")[0],
    budget: req.body.budget || 0,
    version: 1,
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
  };

  travelPlans.set(plan.id, plan);
  res.status(201).json(plan);
});

app.get("/api/travel-plans/:id", (req, res) => {
  const plan = travelPlans.get(req.params.id);
  if (!plan) {
    return res.status(404).json({ error: "Travel plan not found" });
  }

  // Додаємо масив locations до плану
  const planLocations = Array.from(locations.values()).filter(
    (loc) => loc.travel_plan_id === req.params.id
  );

  const planWithLocations = {
    ...plan,
    locations: planLocations,
  };

  res.json(planWithLocations);
});

app.put("/api/travel-plans/:id", (req, res) => {
  const plan = travelPlans.get(req.params.id);
  if (!plan) {
    return res.status(404).json({ error: "Travel plan not found" });
  }

  // Check version for optimistic locking
  if (req.body.version && req.body.version !== plan.version) {
    return res.status(409).json({
      error: "Version conflict",
      current_version: plan.version,
      provided_version: req.body.version,
    });
  }

  // Update plan
  const updatedPlan = {
    ...plan,
    title: req.body.title || plan.title,
    description: req.body.description || plan.description,
    start_date: req.body.start_date || plan.start_date,
    end_date: req.body.end_date || plan.end_date,
    budget: req.body.budget !== undefined ? req.body.budget : plan.budget,
    version: plan.version + 1,
    updated_at: new Date().toISOString(),
  };

  travelPlans.set(plan.id, updatedPlan);
  res.json(updatedPlan);
});

app.delete("/api/travel-plans/:id", (req, res) => {
  if (!travelPlans.has(req.params.id)) {
    return res.status(404).json({ error: "Travel plan not found" });
  }

  // Delete all locations for this plan
  for (const [locId, location] of locations.entries()) {
    if (location.travel_plan_id === req.params.id) {
      locations.delete(locId);
    }
  }

  travelPlans.delete(req.params.id);
  res.status(204).send();
});

// Locations endpoints
app.get("/api/travel-plans/:planId/locations", (req, res) => {
  const planLocations = Array.from(locations.values()).filter(
    (loc) => loc.travel_plan_id === req.params.planId
  );
  res.json(planLocations);
});

app.post("/api/travel-plans/:planId/locations", (req, res) => {
  const plan = travelPlans.get(req.params.planId);
  if (!plan) {
    return res.status(404).json({ error: "Travel plan not found" });
  }

  const location = {
    id: uuidv4(),
    travel_plan_id: req.params.planId,
    name: req.body.name || "New Location",
    description: req.body.description || "",
    arrival_date: req.body.arrival_date || plan.start_date,
    departure_date: req.body.departure_date || plan.end_date,
    budget: req.body.budget || 0,
    order: req.body.order || 1,
    visit_order: req.body.order || 1, // Add visit_order for k6 test compatibility
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
  };

  locations.set(location.id, location);

  // Update plan version
  plan.version++;
  plan.updated_at = new Date().toISOString();
  travelPlans.set(plan.id, plan);

  res.status(201).json(location);
});

app.get("/api/locations/:id", (req, res) => {
  const location = locations.get(req.params.id);
  if (!location) {
    return res.status(404).json({ error: "Location not found" });
  }
  res.json(location);
});

app.put("/api/locations/:id", (req, res) => {
  const location = locations.get(req.params.id);
  if (!location) {
    return res.status(404).json({ error: "Location not found" });
  }

  const plan = travelPlans.get(location.travel_plan_id);
  if (!plan) {
    return res.status(404).json({ error: "Travel plan not found" });
  }

  // Check plan version if provided
  const planVersion = req.query.version ? parseInt(req.query.version) : null;
  if (planVersion && planVersion !== plan.version) {
    return res.status(409).json({
      error: "Plan version conflict",
      current_version: plan.version,
      provided_version: planVersion,
    });
  }

  // Update location
  const updatedLocation = {
    ...location,
    name: req.body.name || location.name,
    description: req.body.description || location.description,
    arrival_date: req.body.arrival_date || location.arrival_date,
    departure_date: req.body.departure_date || location.departure_date,
    budget: req.body.budget !== undefined ? req.body.budget : location.budget,
    order: req.body.order !== undefined ? req.body.order : location.order,
    updated_at: new Date().toISOString(),
  };

  locations.set(location.id, updatedLocation);

  // Update plan version
  plan.version++;
  plan.updated_at = new Date().toISOString();
  travelPlans.set(plan.id, plan);

  res.json(updatedLocation);
});

app.delete("/api/locations/:id", (req, res) => {
  const location = locations.get(req.params.id);
  if (!location) {
    return res.status(404).json({ error: "Location not found" });
  }

  const plan = travelPlans.get(location.travel_plan_id);
  if (plan) {
    plan.version++;
    plan.updated_at = new Date().toISOString();
    travelPlans.set(plan.id, plan);
  }

  locations.delete(req.params.id);
  res.status(204).send();
});

// Start server
const PORT = process.env.PORT || 4567;
app.listen(PORT, () => {
  console.log(`Travel Planner API running on http://localhost:${PORT}`);
  console.log(`Health check: http://localhost:${PORT}/health`);
  console.log(
    `Swagger docs would be at: http://localhost:${PORT}/docs (not implemented in simple version)`
  );
});
