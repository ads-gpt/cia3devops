const ORDER = ["todo", "doing", "done"];

async function api(method, url, body) {
  const res = await fetch(url, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok && res.status !== 204) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.error || res.statusText);
  }
  return res.status === 204 ? null : res.json();
}

function taskCard(t) {
  const li = document.createElement("li");
  li.className = "task";
  const idx = ORDER.indexOf(t.status);
  li.innerHTML = `
    <div class="title"></div>
    <div class="row">
      <span class="badge ${t.priority}">${t.priority}</span>
      <span class="spacer"></span>
      ${idx > 0 ? '<button data-move="-1" title="Move left">&larr;</button>' : ""}
      ${idx < ORDER.length - 1 ? '<button data-move="1" title="Move right">&rarr;</button>' : ""}
      <button class="del" title="Delete">&times;</button>
    </div>`;
  li.querySelector(".title").textContent = t.title;
  li.querySelectorAll("[data-move]").forEach((b) =>
    b.addEventListener("click", () => move(t, Number(b.dataset.move))));
  li.querySelector(".del").addEventListener("click", () => remove(t));
  return li;
}

async function load() {
  const tasks = await api("GET", "/api/tasks");
  document.querySelectorAll(".column").forEach((col) => {
    const ul = col.querySelector("ul");
    ul.replaceChildren(...tasks.filter((t) => t.status === col.dataset.status).map(taskCard));
    col.classList.toggle("done", col.dataset.status === "done");
  });
}

async function move(t, step) {
  await api("PATCH", `/api/tasks/${t.id}`, { status: ORDER[ORDER.indexOf(t.status) + step] });
  load();
}

async function remove(t) {
  await api("DELETE", `/api/tasks/${t.id}`);
  load();
}

document.getElementById("new-task").addEventListener("submit", async (e) => {
  e.preventDefault();
  const title = document.getElementById("title");
  try {
    await api("POST", "/api/tasks", { title: title.value, priority: document.getElementById("priority").value });
    title.value = "";
    load();
  } catch (err) {
    alert(err.message);
  }
});

load();
