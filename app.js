let state = null;
let taskFilter = "active";
let rewardCategory = "All";
let activeView = "questsView";
let lockMode = "setup";
let toastTimer = null;

const CATEGORY_IMAGES = {
  Creative: "🎨",
  Relaxing: "🌿",
  Gaming: "🎮",
  Food: "🍔",
  Entertainment: "🎬",
  Shopping: "🛍️",
  Experiences: "🎟️",
  Sports: "⚽",
  Learning: "📚",
  Mystery: "🎁",
  "Permanent Perks": "⭐",
  Premium: "👑"
};

function rewardImage(reward) {
  return CATEGORY_IMAGES[reward.category] || "🏆";
}

const api = async (path, options = {}) => {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    credentials: "same-origin",
    ...options
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Request failed");
  return data;
};

const postJson = (path, body = {}) => api(path, { method: "POST", body: JSON.stringify(body) });
const deleteJson = (path) => api(path, { method: "DELETE" });

function showToast(message) {
  const toast = document.querySelector("#toast");
  toast.textContent = message;
  toast.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("show"), 2600);
}

function setTheme(theme) {
  document.documentElement.dataset.theme = theme || "light";
}

function taskReward(task) {
  return Number(task.difficulty) * 25 + Number(task.priority) * 10;
}

function taskDamage(task) {
  return 8 + Number(task.difficulty) * 7 + Number(task.priority) * 3;
}

function goalName(goalId) {
  return state.goals.find((goal) => goal.id === goalId)?.title || "General";
}

function priorityLabel(priority) {
  return ["Low", "Normal", "High"][Number(priority)] || "Normal";
}

function difficultyLabel(difficulty) {
  return ["", "Easy", "Medium", "Hard"][Number(difficulty)] || "Easy";
}

function categoryHint(reward) {
  if (reward.kind === "mystery_box") return "Surprise claim from your mystery pool.";
  if (reward.kind === "reward_wheel") return "Random bonus, break, coins, or boss damage.";
  if (reward.kind === "lucky_draw") return "Bigger risk, bigger surprise.";
  if (reward.kind === "double_xp") return "Earn double XP through tomorrow.";
  if (reward.category === "Permanent Perks") return "A durable unlock for real-life flexibility.";
  return `${reward.category} reward`;
}

function selectFocusTask() {
  return [...state.tasks]
    .filter((task) => !task.done)
    .sort((a, b) => (b.priority - a.priority) || (b.difficulty - a.difficulty) || (a.estimate - b.estimate))[0];
}

function renderLock(pinConfigured) {
  lockMode = pinConfigured ? "unlock" : "setup";
  document.querySelector("#lockTitle").textContent = pinConfigured ? "Enter your PIN" : "Set a lock PIN";
  document.querySelector("#lockCopy").textContent = pinConfigured
    ? "Quest Board is locked. Enter your PIN or password to continue."
    : "This is your private local productivity game. Set a PIN or password to keep your progress locked away from anyone else.";
  document.querySelector("#lockFieldLabel").textContent = pinConfigured ? "PIN or password" : "Choose a PIN or password";
  document.querySelector("#lockButtonSubmit").textContent = pinConfigured ? "Unlock" : "Set PIN";
  document.querySelector("#lockPin").value = "";
  document.querySelector("#lockScreen").classList.remove("hidden");
  document.querySelector("#appShell").classList.add("hidden");
}

function renderApp() {
  setTheme(state.user.theme);
  document.querySelector("#lockScreen").classList.add("hidden");
  document.querySelector("#appShell").classList.remove("hidden");
  renderStats();
  renderBoss();
  renderFocus();
  renderGoalOptions();
  renderTasks();
  renderGoals();
  renderCategories();
  renderRewards();
  renderPurchases();
}

function renderStats() {
  document.querySelector("#levelValue").textContent = state.stats.level;
  document.querySelector("#lifetimeXpValue").textContent = `${state.profile.lifetime_xp} lifetime XP`;
  document.querySelector("#spendableXpValue").textContent = state.profile.spendable_xp;
  document.querySelector("#marketWallet").textContent = state.profile.spendable_xp;
  document.querySelector("#coinsValue").textContent = state.profile.coins;
  document.querySelector("#streakValue").textContent = state.stats.streak;
  document.querySelector("#focusScoreValue").textContent = `${state.stats.focusScore}%`;
  document.querySelector("#nextLevelValue").textContent = `${state.stats.nextLevel} XP to next`;
  document.querySelector("#xpMeter").style.width = `${state.stats.levelXp}%`;
  document.querySelector("#todayLabel").textContent = new Intl.DateTimeFormat(undefined, {
    weekday: "long",
    month: "short",
    day: "numeric"
  }).format(new Date(`${state.today}T12:00:00`));
}

function renderBoss() {
  document.querySelector("#bossName").textContent = state.boss.name;
  document.querySelector("#bossSubtitle").textContent = state.boss.subtitle;
  document.querySelector("#bossHpValue").textContent = `${state.boss.hp}/${state.boss.max}`;
  document.querySelector("#bossMeter").style.width = `${state.boss.percent}%`;
  document.querySelector("#bossNote").textContent = state.boss.defeated
    ? "Defeated. Victory chest claimed. A stronger version returns next week."
    : `${state.boss.max - state.boss.hp} damage dealt. Finish quests to claim the weekly chest.`;
}

function renderFocus() {
  const task = selectFocusTask();
  const button = document.querySelector("#completeFocusButton");
  if (!task) {
    document.querySelector("#focusTitle").textContent = "All active quests are clear";
    document.querySelector("#focusMeta").textContent = "Add another concrete action when you are ready to keep the streak alive.";
    button.disabled = true;
    button.dataset.taskId = "";
    return;
  }
  document.querySelector("#focusTitle").textContent = task.title;
  document.querySelector("#focusMeta").textContent = `${goalName(task.goal_id)} - ${difficultyLabel(task.difficulty)} - ${task.estimate} min - +${taskReward(task)} XP - ${taskDamage(task)} boss damage`;
  button.disabled = false;
  button.dataset.taskId = task.id;
}

function renderGoalOptions() {
  const select = document.querySelector("#taskGoal");
  select.innerHTML = '<option value="">General</option>';
  state.goals.forEach((goal) => {
    const option = document.createElement("option");
    option.value = goal.id;
    option.textContent = goal.title;
    select.append(option);
  });
}

function renderTasks() {
  const list = document.querySelector("#taskList");
  list.innerHTML = "";
  let tasks = [...state.tasks];
  if (taskFilter === "active") tasks = tasks.filter((task) => !task.done);
  if (taskFilter === "done") tasks = tasks.filter((task) => task.done);

  if (!tasks.length) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    empty.textContent = taskFilter === "done" ? "Completed quests will appear here." : "Add a quest to start earning XP.";
    list.append(empty);
    return;
  }

  const template = document.querySelector("#taskTemplate");
  tasks.forEach((task) => {
    const node = template.content.firstElementChild.cloneNode(true);
    node.classList.toggle("done", Boolean(task.done));
    node.querySelector("h3").textContent = task.title;
    node.querySelector("p").textContent = goalName(task.goal_id);
    node.querySelector(".reward-pill").textContent = task.done ? `Earned ${task.earned_xp} XP` : `+${taskReward(task)} XP`;
    node.querySelector(".check-button").addEventListener("click", () => toggleTask(task.id));
    node.querySelector(".danger").addEventListener("click", () => deleteTask(task.id));

    const meta = node.querySelector(".quest-meta");
    [priorityLabel(task.priority), difficultyLabel(task.difficulty), `${task.estimate} min`, `${taskDamage(task)} damage`].forEach((label) => {
      const chip = document.createElement("span");
      chip.textContent = label;
      meta.append(chip);
    });
    list.append(node);
  });
}

function renderGoals() {
  const list = document.querySelector("#goalList");
  list.innerHTML = "";
  if (!state.goals.length) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    empty.textContent = "Add a long-term goal to connect tasks to a bigger direction.";
    list.append(empty);
    return;
  }

  const template = document.querySelector("#goalTemplate");
  state.goals.forEach((goal) => {
    const progress = state.goalProgress[String(goal.id)];
    const node = template.content.firstElementChild.cloneNode(true);
    node.querySelector(".area-pill").textContent = goal.area;
    node.querySelector("h3").textContent = goal.title;
    node.querySelector(".goal-meter span").style.width = `${progress.percent}%`;
    node.querySelector("p").textContent = `${progress.done}/${progress.target} milestones complete`;
    node.querySelector(".danger").addEventListener("click", () => deleteGoal(goal.id));
    list.append(node);
  });
}

function renderCategories() {
  const strip = document.querySelector("#categoryStrip");
  const categories = ["All", ...new Set(state.rewards.map((reward) => reward.category))];
  if (!categories.includes(rewardCategory)) rewardCategory = "All";
  strip.innerHTML = "";
  categories.forEach((category) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = `category-button${category === rewardCategory ? " active" : ""}`;
    button.textContent = category;
    button.addEventListener("click", () => {
      rewardCategory = category;
      renderCategories();
      renderRewards();
    });
    strip.append(button);
  });
}

function renderRewards() {
  const list = document.querySelector("#rewardList");
  list.innerHTML = "";
  const rewards = state.rewards.filter((reward) => rewardCategory === "All" || reward.category === rewardCategory);
  const template = document.querySelector("#rewardTemplate");
  rewards.forEach((reward) => {
    const node = template.content.firstElementChild.cloneNode(true);
    node.querySelector(".reward-image").textContent = rewardImage(reward);
    node.querySelector(".area-pill").textContent = reward.category;
    node.querySelector("h3").textContent = reward.title;
    node.querySelector("p").textContent = categoryHint(reward);
    const button = node.querySelector("button");
    button.textContent = `${reward.cost} XP`;
    button.setAttribute("aria-label", `Buy ${reward.title} for ${reward.cost} XP`);
    button.dataset.rewardId = reward.id;
    button.disabled = state.profile.spendable_xp < reward.cost;
    button.addEventListener("click", () => buyReward(reward.id, reward.title));
    list.append(node);
  });
}

function renderPurchases() {
  const list = document.querySelector("#purchaseList");
  list.innerHTML = "";
  if (!state.purchases.length) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    empty.textContent = "Rewards you buy and bonus chests will show up here.";
    list.append(empty);
    return;
  }
  state.purchases.forEach((purchase) => {
    const item = document.createElement("article");
    item.className = "loot-item";
    item.innerHTML = `<h3></h3><p></p>`;
    item.querySelector("h3").textContent = purchase.title;
    item.querySelector("p").textContent = `${purchase.category} - ${purchase.cost} XP - ${purchase.note || "Claimed"}`;
    list.append(item);
  });
}

async function refresh() {
  state = await api("/api/state");
  renderApp();
}

async function toggleTask(taskId) {
  state = await postJson(`/api/tasks/${taskId}/toggle`);
  renderApp();
  showToast("Quest updated.");
}

async function deleteTask(taskId) {
  state = await deleteJson(`/api/tasks/${taskId}`);
  renderApp();
  showToast("Quest deleted.");
}

async function deleteGoal(goalId) {
  state = await deleteJson(`/api/goals/${goalId}`);
  renderApp();
  showToast("Goal deleted. Linked quests moved to General.");
}

async function buyReward(rewardId, title) {
  try {
    state = await postJson(`/api/rewards/${rewardId}/buy`);
    renderApp();
    showToast(`${title} claimed. Check Recent Loot.`);
  } catch (error) {
    showToast(error.message);
  }
}

function switchView(viewId) {
  activeView = viewId;
  document.querySelectorAll(".view-panel").forEach((view) => view.classList.toggle("hidden", view.id !== viewId));
  document.querySelectorAll(".nav-button").forEach((button) => button.classList.toggle("active", button.dataset.view === viewId));
  const titles = {
    marketView: "Choose a reward worth earning.",
    rulesView: "Follow the rules, keep it honest.",
    questsView: "Choose the next small quest."
  };
  document.querySelector("#screenTitle").textContent = titles[viewId] || titles.questsView;
}

document.querySelector("#lockForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = document.querySelector("#lockMessage");
  message.textContent = "";
  try {
    await postJson(lockMode === "setup" ? "/api/setup-pin" : "/api/unlock", {
      pin: document.querySelector("#lockPin").value
    });
    await refresh();
  } catch (error) {
    message.textContent = error.message;
  }
});

document.querySelector("#taskForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const title = document.querySelector("#taskTitle").value.trim();
  if (!title) return;
  state = await postJson("/api/tasks", {
    title,
    goal_id: document.querySelector("#taskGoal").value || null,
    difficulty: Number(document.querySelector("#taskDifficulty").value),
    priority: Number(document.querySelector("#taskPriority").value),
    estimate: Number(document.querySelector("#taskEstimate").value)
  });
  event.target.reset();
  document.querySelector("#taskEstimate").value = 25;
  renderApp();
  showToast("Quest added.");
});

document.querySelector("#goalForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const title = document.querySelector("#goalTitle").value.trim();
  if (!title) return;
  state = await postJson("/api/goals", {
    title,
    area: document.querySelector("#goalArea").value,
    target: Number(document.querySelector("#goalTarget").value)
  });
  event.target.reset();
  document.querySelector("#goalTarget").value = 20;
  renderApp();
  showToast("Goal added.");
});

document.querySelectorAll(".segment").forEach((button) => {
  button.addEventListener("click", () => {
    taskFilter = button.dataset.filter;
    document.querySelectorAll(".segment").forEach((item) => item.classList.toggle("active", item === button));
    renderTasks();
  });
});

document.querySelectorAll(".nav-button").forEach((button) => {
  button.addEventListener("click", () => switchView(button.dataset.view));
});

document.querySelector("#completeFocusButton").addEventListener("click", async (event) => {
  const taskId = event.currentTarget.dataset.taskId;
  if (taskId) await toggleTask(taskId);
});

document.querySelector("#themeButton").addEventListener("click", async () => {
  const nextTheme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  state = await postJson("/api/settings/theme", { theme: nextTheme });
  renderApp();
});

document.querySelector("#lockButton").addEventListener("click", async () => {
  await postJson("/api/lock");
  state = null;
  renderLock(true);
});

(async function init() {
  const status = await api("/api/status");
  if (status.unlocked) {
    await refresh();
  } else {
    renderLock(status.pinConfigured);
  }
  switchView(activeView);
})();

if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => {
      // Offline/installable support is a nice-to-have; ignore failures.
    });
  });
}
