/* WiFi Guardian — halaman Pembelajaran & Kuis. */
(function () {
  "use strict";

  const WG = window.WG;
  if (!WG) return;

  const SLUG_PATTERN = /^[a-z0-9][a-z0-9_-]{1,63}$/;
  const LEVELS = [1, 2, 3, 4, 5];

  const state = {
    activeTab: "progress",
    progress: {
      limit: 10,
      offset: 0,
      total: 0,
      items: [],
      requestId: 0,
    },
    quiz: {
      limit: 10,
      offset: 0,
      total: 0,
      items: [],
      requestId: 0,
      loaded: false,
      passScore: 70,
    },
  };

  function byId(id) {
    return document.getElementById(id);
  }

  function setText(id, value) {
    const node = byId(id);
    if (node) node.textContent = String(value);
  }

  function tableWrapOf(tbodyId) {
    const body = byId(tbodyId);
    return body ? body.closest(".table-wrap") : null;
  }

  /* ------------------------------------------------------------------ */
  /* Tab                                                                 */
  /* ------------------------------------------------------------------ */

  function activateTab(tab) {
    const changed = state.activeTab !== tab;
    state.activeTab = tab;
    WG.qsa("[data-learning-tab]").forEach((button) => {
      const active = button.dataset.learningTab === tab;
      button.classList.toggle("is-active", active);
      button.setAttribute("aria-selected", active ? "true" : "false");
    });
    byId("panel-progress").hidden = tab !== "progress";
    byId("panel-quiz").hidden = tab !== "quiz";

    if (tab === "quiz" && (changed || !state.quiz.loaded)) {
      loadQuiz();
    }
  }

  /* ------------------------------------------------------------------ */
  /* Kartu level                                                         */
  /* ------------------------------------------------------------------ */

  function renderLevelCards(items) {
    LEVELS.forEach((level) => {
      const levelItems = items.filter((item) => item.level === level);
      const total = levelItems.length;
      const completed = levelItems.filter(
        (item) => item.status === "completed"
      ).length;
      const percent = total > 0 ? Math.round((completed / total) * 100) : 0;

      const bar = byId("level-bar-" + level);
      if (bar) bar.style.width = percent + "%";
      const stat = byId("level-stat-" + level);
      if (stat) {
        stat.textContent =
          total > 0
            ? completed + "/" + total + " materi selesai · " + percent + "%"
            : "Belum ada catatan";
      }
    });
  }

  async function loadLevelSummary() {
    try {
      const payload = await WG.api("GET", "/api/learning/progress", {
        query: { limit: 500 },
      });
      const items = Array.isArray(payload.data) ? payload.data : [];
      renderLevelCards(items);
    } catch (error) {
      LEVELS.forEach((level) => {
        const stat = byId("level-stat-" + level);
        if (stat) stat.textContent = "Gagal memuat ringkasan";
        const bar = byId("level-bar-" + level);
        if (bar) bar.style.width = "0%";
      });
    }
  }

  /* ------------------------------------------------------------------ */
  /* Progres materi                                                      */
  /* ------------------------------------------------------------------ */

  function progressFilters() {
    return {
      level: byId("progress-filter-level").value,
      status: byId("progress-filter-status").value,
    };
  }

  function showProgressLoading() {
    const tbody = byId("progress-table-body");
    WG.clear(tbody);
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 6;
    const block = document.createElement("div");
    block.className = "loading-block";
    block.appendChild(
      WG.text("span", "skeleton skeleton-text", "Memuat progres materi…")
    );
    cell.appendChild(block);
    row.appendChild(cell);
    tbody.appendChild(row);
    const wrap = tableWrapOf("progress-table-body");
    if (wrap) wrap.hidden = false;
    byId("progress-empty").hidden = true;
    byId("progress-pagination").hidden = true;
  }

  function renderProgressRows(items) {
    const tbody = byId("progress-table-body");
    WG.clear(tbody);

    items.forEach((item) => {
      const row = document.createElement("tr");

      const keyCell = document.createElement("td");
      keyCell.appendChild(WG.text("code", "", item.lesson_key));
      row.appendChild(keyCell);

      const levelCell = document.createElement("td");
      levelCell.appendChild(WG.badge("Level " + item.level, "info"));
      row.appendChild(levelCell);

      const statusCell = document.createElement("td");
      statusCell.appendChild(
        item.status === "completed"
          ? WG.badge("Selesai", "success", "check")
          : WG.badge("Sedang berjalan", "warning", "activity")
      );
      row.appendChild(statusCell);

      const completedCell = document.createElement("td");
      completedCell.textContent = item.completed_at
        ? WG.formatDateTime(item.completed_at)
        : "—";
      row.appendChild(completedCell);

      const updatedCell = document.createElement("td");
      updatedCell.textContent = WG.formatDateTime(item.updated_at);
      row.appendChild(updatedCell);

      const actionCell = document.createElement("td");
      actionCell.className = "td-actions";
      const group = document.createElement("div");
      group.className = "action-group";

      const editBtn = document.createElement("button");
      editBtn.type = "button";
      editBtn.className = "btn btn-ghost btn-sm";
      editBtn.appendChild(WG.icon("edit", 14));
      editBtn.appendChild(document.createTextNode("Edit"));
      editBtn.addEventListener("click", () => openProgressEdit(item));
      group.appendChild(editBtn);

      const deleteBtn = document.createElement("button");
      deleteBtn.type = "button";
      deleteBtn.className = "btn btn-danger-ghost btn-sm";
      deleteBtn.appendChild(WG.icon("trash", 14));
      deleteBtn.appendChild(document.createTextNode("Hapus"));
      deleteBtn.addEventListener("click", () => deleteProgress(item));
      group.appendChild(deleteBtn);

      actionCell.appendChild(group);
      row.appendChild(actionCell);
      tbody.appendChild(row);
    });
  }

  function setProgressPagination(total) {
    const pagination = byId("progress-pagination");
    if (total === 0) {
      pagination.hidden = true;
      return;
    }
    pagination.hidden = false;
    const offset = state.progress.offset;
    const end = offset + state.progress.items.length;
    setText(
      "progress-page-info",
      "Menampilkan " +
        (offset + 1) +
        "–" +
        end +
        " dari " +
        total +
        " catatan materi"
    );
    byId("progress-prev").disabled = offset <= 0;
    byId("progress-next").disabled = offset + state.progress.limit >= total;
  }

  async function loadProgress() {
    const requestId = ++state.progress.requestId;
    const filters = progressFilters();
    showProgressLoading();

    try {
      const payload = await WG.api("GET", "/api/learning/progress", {
        query: {
          level: filters.level,
          status: filters.status,
          limit: state.progress.limit,
          offset: state.progress.offset,
        },
      });
      if (requestId !== state.progress.requestId) return;

      const items = Array.isArray(payload.data) ? payload.data : [];
      const meta = payload.meta || {};
      const total = typeof meta.total === "number" ? meta.total : items.length;

      if (items.length === 0 && total > 0 && state.progress.offset > 0) {
        state.progress.offset = Math.max(
          0,
          Math.floor((total - 1) / state.progress.limit) * state.progress.limit
        );
        await loadProgress();
        return;
      }

      state.progress.items = items;
      state.progress.total = total;

      const wrap = tableWrapOf("progress-table-body");
      const empty = byId("progress-empty");
      if (total === 0) {
        if (wrap) wrap.hidden = true;
        WG.clear(byId("progress-table-body"));
        empty.hidden = false;
        const hasFilters = Boolean(filters.level || filters.status);
        setText(
          "progress-empty-text",
          hasFilters
            ? "Tidak ada catatan progres yang cocok dengan filter level atau status yang dipilih."
            : "Mulai catat materi pertama yang sedang Anda pelajari atau yang sudah selesai."
        );
        setProgressPagination(0);
        return;
      }

      if (wrap) wrap.hidden = false;
      empty.hidden = true;
      renderProgressRows(items);
      setProgressPagination(total);
    } catch (error) {
      if (requestId !== state.progress.requestId) return;
      state.progress.items = [];
      state.progress.total = 0;
      const wrap = tableWrapOf("progress-table-body");
      if (wrap) wrap.hidden = false;
      const tbody = byId("progress-table-body");
      WG.clear(tbody);
      const row = document.createElement("tr");
      const cell = document.createElement("td");
      cell.colSpan = 6;
      cell.appendChild(
        WG.errorBlock(error.message || "Progres materi tidak dapat dimuat.")
      );
      row.appendChild(cell);
      tbody.appendChild(row);
      byId("progress-empty").hidden = true;
      byId("progress-pagination").hidden = true;
      WG.toast(error.message || "Progres materi tidak dapat dimuat.", "danger");
    }
  }

  function clearProgressErrors() {
    WG.qsa("[data-progress-error]", byId("progress-form")).forEach((node) => {
      node.textContent = "";
      const wrap = node.closest(".form-field");
      if (wrap) wrap.classList.remove("has-error");
    });
    const box = byId("progress-form-error");
    box.hidden = true;
    box.textContent = "";
  }

  function showProgressError(error) {
    clearProgressErrors();
    const box = byId("progress-form-error");
    box.textContent = error.message || "Progres materi tidak dapat disimpan.";
    box.hidden = false;
    const fields = error.fields || {};
    WG.qsa("[data-progress-error]", byId("progress-form")).forEach((node) => {
      const key = node.dataset.progressError;
      if (key && Object.prototype.hasOwnProperty.call(fields, key)) {
        node.textContent = String(fields[key]);
        const wrap = node.closest(".form-field");
        if (wrap) wrap.classList.add("has-error");
      }
    });
  }

  function openProgressCreate() {
    const form = byId("progress-form");
    form.reset();
    const key = byId("progress-lesson-key");
    key.disabled = false;
    key.readOnly = false;
    key.value = "";
    setText(
      "progress-key-hint",
      "Contoh: level-1-ip-address, level-2-subnetting. Slug 2–64 karakter."
    );
    byId("progress-level").value = "1";
    byId("progress-status").value = "in_progress";
    setText("progress-form-title", "Tambah Progres Materi");
    setText("progress-submit", "Simpan Progres");
    clearProgressErrors();
    const dialog = byId("progress-dialog");
    if (dialog.open) dialog.close();
    dialog.showModal();
    window.setTimeout(() => key.focus(), 30);
  }

  function openProgressEdit(item) {
    const form = byId("progress-form");
    form.reset();
    const key = byId("progress-lesson-key");
    key.value = item.lesson_key;
    key.disabled = true;
    key.readOnly = true;
    setText(
      "progress-key-hint",
      "Kunci materi adalah identitas catatan dan tidak dapat diubah saat pembaruan."
    );
    byId("progress-level").value = String(item.level);
    byId("progress-status").value = item.status;
    setText("progress-form-title", "Ubah Progres Materi");
    setText("progress-submit", "Perbarui Progres");
    clearProgressErrors();
    const dialog = byId("progress-dialog");
    if (dialog.open) dialog.close();
    dialog.showModal();
    window.setTimeout(() => byId("progress-level").focus(), 30);
  }

  async function submitProgress(event) {
    event.preventDefault();
    clearProgressErrors();

    const keyInput = byId("progress-lesson-key");
    const key = keyInput.value.trim();
    const level = Number.parseInt(byId("progress-level").value, 10);
    const status = byId("progress-status").value;
    const isEdit = keyInput.disabled;
    const box = byId("progress-form-error");
    let hasError = false;

    if (!SLUG_PATTERN.test(key)) {
      setText(
        "progress-form-error",
        "Kunci materi harus berupa slug 2–64 karakter: huruf kecil, angka, tanda hubung, atau garis bawah."
      );
      const keyError = byId("progress-form").querySelector(
        '[data-progress-error="lesson_key"]'
      );
      if (keyError) {
        keyError.textContent =
          "Gunakan huruf kecil, angka, '-' atau '_', diawali huruf/angka (2–64 karakter).";
        const wrap = keyError.closest(".form-field");
        if (wrap) wrap.classList.add("has-error");
      }
      hasError = true;
    }
    if (!LEVELS.includes(level)) {
      setText("progress-form-error", "Level harus antara 1 dan 5.");
      hasError = true;
    }
    if (!["in_progress", "completed"].includes(status)) {
      setText("progress-form-error", "Status progres tidak dikenal.");
      hasError = true;
    }
    if (hasError) {
      box.hidden = false;
      if (!isEdit) keyInput.focus();
      return;
    }

    const submit = byId("progress-submit");
    submit.disabled = true;
    try {
      await WG.api(
        "PUT",
        "/api/learning/progress/" + encodeURIComponent(key),
        { body: { level: level, status: status } }
      );
      byId("progress-dialog").close();
      WG.toast(
        isEdit
          ? "Progres materi berhasil diperbarui."
          : "Progres materi berhasil disimpan.",
        "success"
      );
      await Promise.all([loadProgress(), loadLevelSummary()]);
    } catch (error) {
      showProgressError(error);
    } finally {
      submit.disabled = false;
    }
  }

  async function deleteProgress(item) {
    const confirmed = await WG.confirm({
      title: "Hapus Progres Materi",
      message:
        'Hapus catatan progres untuk kunci materi "' +
        item.lesson_key +
        '"? Tindakan ini tidak dapat dibatalkan.',
      confirmLabel: "Hapus Progres",
      danger: true,
    });
    if (!confirmed) return;

    try {
      await WG.api(
        "DELETE",
        "/api/learning/progress/" + encodeURIComponent(item.lesson_key)
      );
      WG.toast("Catatan progres materi berhasil dihapus.", "success");
      await Promise.all([loadProgress(), loadLevelSummary()]);
    } catch (error) {
      WG.toast(error.message || "Progres materi tidak dapat dihapus.", "danger");
    }
  }

  /* ------------------------------------------------------------------ */
  /* Hasil kuis                                                          */
  /* ------------------------------------------------------------------ */

  function quizFilterLevel() {
    return byId("quiz-filter-level").value;
  }

  function updatePassScore(passScore) {
    const value = typeof passScore === "number" ? passScore : 70;
    state.quiz.passScore = value;
    setText("learning-pass-info", value);
    setText("quiz-pass-badge", "Lulus ≥ " + value);
  }

  function quizTimeLabel(iso) {
    const date = new Date(iso);
    if (Number.isNaN(date.getTime())) return "—";
    try {
      return new Intl.DateTimeFormat("id-ID", {
        day: "2-digit",
        month: "short",
        hour: "2-digit",
        minute: "2-digit",
      }).format(date);
    } catch (error) {
      return WG.formatDateTime(iso);
    }
  }

  function renderQuizChart(items, meta) {
    const canvas = byId("chart-quiz");
    const empty = byId("chart-quiz-empty");
    const emptyText = empty ? empty.querySelector("p") : null;
    const passScore =
      meta && typeof meta.pass_score === "number" ? meta.pass_score : 70;

    if (!items.length) {
      WG.destroyChart("chart-quiz");
      if (canvas) canvas.hidden = true;
      if (empty) empty.hidden = false;
      if (emptyText) {
        emptyText.textContent = "Belum ada hasil kuis untuk digambarkan.";
      }
      setText("quiz-chart-note", "Belum ada hasil kuis pada filter ini.");
      return;
    }

    if (canvas) canvas.hidden = false;
    if (empty) empty.hidden = true;

    const chronological = items.slice().reverse();
    const labels = chronological.map((item) => quizTimeLabel(item.created_at));
    const scores = chronological.map((item) => Number(item.score));
    const passLine = scores.map(() => passScore);

    WG.renderChart("chart-quiz", {
      type: "line",
      data: {
        labels: labels,
        datasets: [
          {
            label: "Skor kuis",
            data: scores,
            borderColor: "#e2562b",
            backgroundColor: "rgba(226, 86, 43, 0.1)",
            fill: true,
            tension: 0.32,
            borderWidth: 2.5,
            pointRadius: 3.5,
            pointHoverRadius: 5,
            pointBackgroundColor: "#e2562b",
            pointBorderColor: "#faf7ef",
            pointBorderWidth: 1.5,
            spanGaps: true,
          },
          {
            label: "Ambang lulus (" + passScore + ")",
            data: passLine,
            borderColor: "rgba(154, 100, 8, 0.9)",
            borderDash: [6, 5],
            borderWidth: 1.5,
            pointRadius: 0,
            pointHoverRadius: 0,
            fill: false,
            tension: 0,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: { position: "bottom" },
          tooltip: {
            callbacks: {
              label: function (context) {
                if (context.datasetIndex === 0) {
                  const item = chronological[context.dataIndex];
                  return (
                    "Skor " +
                    context.parsed.y +
                    " · " +
                    item.correct_count +
                    "/" +
                    item.total_count +
                    " benar · " +
                    (item.passed ? "Lulus" : "Belum lulus")
                  );
                }
                return "Ambang lulus: " + context.parsed.y;
              },
            },
          },
        },
        scales: {
          y: {
            min: 0,
            max: 100,
            ticks: { stepSize: 20, color: "#6d665a" },
            grid: { color: "rgba(23, 22, 20, 0.1)" },
            title: {
              display: true,
              text: "Skor (0–100)",
              color: "#6d665a",
            },
          },
          x: {
            grid: { display: false },
            ticks: { color: "#6d665a", maxRotation: 0, autoSkip: true, maxTicksLimit: 7 },
          },
        },
      },
    });

    const total = meta && typeof meta.total === "number" ? meta.total : items.length;
    const suffix = total > items.length ? " dari total " + total : "";
    setText(
      "quiz-chart-note",
      "Menampilkan " + items.length + " percobaan terbaru" + suffix + "."
    );
  }

  function showQuizChartError(error) {
    WG.destroyChart("chart-quiz");
    const canvas = byId("chart-quiz");
    const empty = byId("chart-quiz-empty");
    const emptyText = empty ? empty.querySelector("p") : null;
    if (canvas) canvas.hidden = true;
    if (empty) empty.hidden = false;
    if (emptyText) {
      emptyText.textContent =
        error.message || "Grafik hasil kuis tidak dapat dimuat.";
    }
    setText("quiz-chart-note", "Grafik hasil kuis tidak dapat dimuat.");
  }

  function showQuizLoading() {
    const wrap = tableWrapOf("quiz-table-body");
    if (wrap) wrap.hidden = false;
    byId("quiz-empty").hidden = true;
    byId("quiz-pagination").hidden = true;
    const tbody = byId("quiz-table-body");
    WG.clear(tbody);
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 8;
    const block = document.createElement("div");
    block.className = "loading-block";
    block.appendChild(
      WG.text("span", "skeleton skeleton-text", "Memuat hasil kuis…")
    );
    cell.appendChild(block);
    row.appendChild(cell);
    tbody.appendChild(row);
    setText("quiz-chart-note", "Memuat hasil kuis…");
    const empty = byId("chart-quiz-empty");
    if (empty) empty.hidden = true;
  }

  function renderQuizRows(items) {
    const tbody = byId("quiz-table-body");
    WG.clear(tbody);

    items.forEach((item) => {
      const row = document.createElement("tr");

      const timeCell = document.createElement("td");
      timeCell.textContent = WG.formatDateTime(item.created_at);
      row.appendChild(timeCell);

      const quizKeyCell = document.createElement("td");
      quizKeyCell.appendChild(WG.text("code", "", item.quiz_key));
      row.appendChild(quizKeyCell);

      const lessonCell = document.createElement("td");
      if (item.lesson_key) {
        lessonCell.appendChild(WG.text("code", "", item.lesson_key));
      } else {
        lessonCell.textContent = "—";
      }
      row.appendChild(lessonCell);

      const levelCell = document.createElement("td");
      levelCell.appendChild(WG.badge("Level " + item.level, "info"));
      row.appendChild(levelCell);

      const countCell = document.createElement("td");
      countCell.textContent = item.correct_count + " / " + item.total_count;
      row.appendChild(countCell);

      const scoreCell = document.createElement("td");
      const scoreWrap = document.createElement("div");
      scoreWrap.className = "score-cell";
      scoreWrap.appendChild(WG.text("span", "", item.score));
      const bar = document.createElement("div");
      bar.className = "score-bar";
      const fill = document.createElement("span");
      const clamped = Math.max(0, Math.min(100, Number(item.score) || 0));
      fill.style.width = clamped + "%";
      bar.appendChild(fill);
      scoreWrap.appendChild(bar);
      scoreCell.appendChild(scoreWrap);
      row.appendChild(scoreCell);

      const statusCell = document.createElement("td");
      statusCell.appendChild(
        item.passed
          ? WG.badge("Lulus", "success", "check")
          : WG.badge("Belum Lulus", "warning", "alert")
      );
      row.appendChild(statusCell);

      const actionCell = document.createElement("td");
      actionCell.className = "td-actions";
      const detailBtn = document.createElement("button");
      detailBtn.type = "button";
      detailBtn.className = "btn btn-ghost btn-sm";
      detailBtn.appendChild(WG.icon("info", 14));
      detailBtn.appendChild(document.createTextNode("Detail"));
      detailBtn.addEventListener("click", () => showQuizDetail(item));
      actionCell.appendChild(detailBtn);
      row.appendChild(actionCell);

      tbody.appendChild(row);
    });
  }

  function setQuizPagination(total) {
    const pagination = byId("quiz-pagination");
    if (total === 0) {
      pagination.hidden = true;
      return;
    }
    pagination.hidden = false;
    const offset = state.quiz.offset;
    const end = offset + state.quiz.items.length;
    setText(
      "quiz-page-info",
      "Menampilkan " +
        (offset + 1) +
        "–" +
        end +
        " dari " +
        total +
        " hasil kuis"
    );
    byId("quiz-prev").disabled = offset <= 0;
    byId("quiz-next").disabled = offset + state.quiz.limit >= total;
  }

  function showQuizDetail(item) {
    const passScore =
      typeof item.pass_score === "number" ? item.pass_score : state.quiz.passScore;
    WG.showDetail({
      eyebrow: "Hasil Kuis",
      title: item.quiz_key,
      subtitle: "Level " + item.level + " · " + WG.formatDateTime(item.created_at),
      rows: [
        { label: "Kunci kuis", value: item.quiz_key },
        { label: "Kunci materi", value: item.lesson_key || "—" },
        { label: "Level", value: "Level " + item.level },
        { label: "Waktu dicatat", value: WG.formatDateTime(item.created_at) },
        { label: "Jawaban benar", value: item.correct_count },
        { label: "Total soal", value: item.total_count },
        { label: "Skor", value: item.score + " / 100" },
        { label: "Ambang lulus", value: passScore },
        { label: "Status", value: item.passed ? "Lulus" : "Belum lulus" },
        { label: "ID hasil", value: "#" + item.id },
      ],
    });
  }

  async function loadQuiz() {
    state.quiz.loaded = true;
    const requestId = ++state.quiz.requestId;
    const level = quizFilterLevel();
    showQuizLoading();

    const [tableResult, chartResult] = await Promise.allSettled([
      WG.api("GET", "/api/learning/quiz-results", {
        query: {
          level: level,
          limit: state.quiz.limit,
          offset: state.quiz.offset,
        },
      }),
      WG.api("GET", "/api/learning/quiz-results", {
        query: { level: level, limit: 50, offset: 0 },
      }),
    ]);

    if (requestId !== state.quiz.requestId) return;

    const chartMeta =
      chartResult.status === "fulfilled" ? chartResult.value.meta || {} : {};
    const tableMeta =
      tableResult.status === "fulfilled" ? tableResult.value.meta || {} : {};
    updatePassScore(
      typeof tableMeta.pass_score === "number"
        ? tableMeta.pass_score
        : typeof chartMeta.pass_score === "number"
          ? chartMeta.pass_score
          : state.quiz.passScore
    );

    if (chartResult.status === "fulfilled") {
      const chartItems = Array.isArray(chartResult.value.data)
        ? chartResult.value.data
        : [];
      renderQuizChart(chartItems, chartMeta);
    } else {
      showQuizChartError(
        chartResult.reason || new Error("Grafik hasil kuis tidak dapat dimuat.")
      );
    }

    const wrap = tableWrapOf("quiz-table-body");
    const empty = byId("quiz-empty");
    if (tableResult.status === "rejected") {
      state.quiz.items = [];
      state.quiz.total = 0;
      if (wrap) wrap.hidden = false;
      const tbody = byId("quiz-table-body");
      WG.clear(tbody);
      const row = document.createElement("tr");
      const cell = document.createElement("td");
      cell.colSpan = 8;
      cell.appendChild(
        WG.errorBlock(
          (tableResult.reason && tableResult.reason.message) ||
            "Hasil kuis tidak dapat dimuat."
        )
      );
      row.appendChild(cell);
      tbody.appendChild(row);
      empty.hidden = true;
      byId("quiz-pagination").hidden = true;
      WG.toast(
        (tableResult.reason && tableResult.reason.message) ||
          "Hasil kuis tidak dapat dimuat.",
        "danger"
      );
      return;
    }

    const items = Array.isArray(tableResult.value.data) ? tableResult.value.data : [];
    const total =
      typeof tableMeta.total === "number" ? tableMeta.total : items.length;

    if (items.length === 0 && total > 0 && state.quiz.offset > 0) {
      state.quiz.offset = Math.max(
        0,
        Math.floor((total - 1) / state.quiz.limit) * state.quiz.limit
      );
      await loadQuiz();
      return;
    }

    state.quiz.items = items;
    state.quiz.total = total;

    if (total === 0) {
      if (wrap) wrap.hidden = true;
      WG.clear(byId("quiz-table-body"));
      empty.hidden = false;
      setText(
        "quiz-empty-text",
        level
          ? "Belum ada hasil kuis untuk Level " + level + ". Pilih level lain atau catat hasil kuis baru."
          : 'Gunakan formulir "Catat Hasil Kuis" untuk menyimpan percobaan kuis pertama Anda.'
      );
      setQuizPagination(0);
      return;
    }

    if (wrap) wrap.hidden = false;
    empty.hidden = true;
    renderQuizRows(items);
    setQuizPagination(total);
  }

  function clearQuizErrors() {
    WG.qsa("[data-quiz-error]", byId("quiz-form")).forEach((node) => {
      node.textContent = "";
      const wrap = node.closest(".form-field");
      if (wrap) wrap.classList.remove("has-error");
    });
    const box = byId("quiz-form-error");
    box.hidden = true;
    box.textContent = "";
  }

  function showQuizError(error) {
    clearQuizErrors();
    const box = byId("quiz-form-error");
    box.textContent = error.message || "Hasil kuis tidak dapat disimpan.";
    box.hidden = false;
    const fields = error.fields || {};
    WG.qsa("[data-quiz-error]", byId("quiz-form")).forEach((node) => {
      const key = node.dataset.quizError;
      if (key && Object.prototype.hasOwnProperty.call(fields, key)) {
        node.textContent = String(fields[key]);
        const wrap = node.closest(".form-field");
        if (wrap) wrap.classList.add("has-error");
      }
    });
  }

  function markQuizField(key, message) {
    const node = byId("quiz-form").querySelector('[data-quiz-error="' + key + '"]');
    if (node) {
      node.textContent = message;
      const wrap = node.closest(".form-field");
      if (wrap) wrap.classList.add("has-error");
    }
  }

  async function submitQuiz(event) {
    event.preventDefault();
    clearQuizErrors();

    const quizKey = byId("quiz-key").value.trim();
    const lessonKey = byId("quiz-lesson-key").value.trim();
    const level = Number.parseInt(byId("quiz-level").value, 10);
    const correctRaw = byId("quiz-correct").value.trim();
    const totalRaw = byId("quiz-total").value.trim();

    let hasError = false;
    let errorSummary = "";

    if (!SLUG_PATTERN.test(quizKey)) {
      markQuizField(
        "quiz_key",
        "Gunakan slug 2–64 karakter: huruf kecil, angka, '-' atau '_'."
      );
      errorSummary = "Kunci kuis belum valid.";
      hasError = true;
    }
    if (lessonKey && !SLUG_PATTERN.test(lessonKey)) {
      markQuizField(
        "lesson_key",
        "Kunci materi harus slug 2–64 karakter atau dikosongkan."
      );
      errorSummary = errorSummary || "Kunci materi belum valid.";
      hasError = true;
    }
    if (!LEVELS.includes(level)) {
      markQuizField("level", "Level harus antara 1 dan 5.");
      errorSummary = errorSummary || "Level belum valid.";
      hasError = true;
    }

    const correctValid = /^\d+$/.test(correctRaw);
    const totalValid = /^\d+$/.test(totalRaw);
    const correct = correctValid ? Number.parseInt(correctRaw, 10) : NaN;
    const total = totalValid ? Number.parseInt(totalRaw, 10) : NaN;

    if (!correctValid || correct < 0 || correct > 100) {
      markQuizField(
        "correct_count",
        "Jawaban benar harus bilangan bulat 0–100."
      );
      errorSummary = errorSummary || "Jumlah jawaban benar belum valid.";
      hasError = true;
    }
    if (!totalValid || total < 1 || total > 100) {
      markQuizField("total_count", "Total soal harus bilangan bulat 1–100.");
      errorSummary = errorSummary || "Total soal belum valid.";
      hasError = true;
    }
    if (
      correctValid &&
      totalValid &&
      correct >= 0 &&
      total >= 1 &&
      correct > total
    ) {
      markQuizField(
        "correct_count",
        "Jawaban benar tidak boleh melebihi total soal."
      );
      errorSummary = errorSummary || "Jawaban benar melebihi total soal.";
      hasError = true;
    }

    if (hasError) {
      const box = byId("quiz-form-error");
      box.textContent = errorSummary || "Periksa kembali isian formulir kuis.";
      box.hidden = false;
      return;
    }

    const payload = {
      quiz_key: quizKey,
      level: level,
      correct_count: correct,
      total_count: total,
    };
    if (lessonKey) payload.lesson_key = lessonKey;

    const submit = byId("quiz-submit");
    submit.disabled = true;
    try {
      const result = await WG.api("POST", "/api/learning/quiz-results", {
        body: payload,
      });
      const data = result.data || {};
      byId("quiz-form").reset();
      clearQuizErrors();
      WG.toast(
        "Hasil kuis disimpan: skor " +
          data.score +
          " (" +
          (data.passed ? "Lulus" : "Belum lulus") +
          ").",
        data.passed ? "success" : "info"
      );
      await loadQuiz();
    } catch (error) {
      showQuizError(error);
    } finally {
      submit.disabled = false;
    }
  }

  /* ------------------------------------------------------------------ */
  /* Inisialisasi                                                        */
  /* ------------------------------------------------------------------ */

  function bindEvents() {
    WG.qsa("[data-learning-tab]").forEach((button) => {
      button.addEventListener("click", () =>
        activateTab(button.dataset.learningTab)
      );
    });

    byId("progress-add-btn").addEventListener("click", openProgressCreate);
    byId("progress-empty-add").addEventListener("click", openProgressCreate);
    byId("progress-refresh-btn").addEventListener("click", () => {
      Promise.all([loadProgress(), loadLevelSummary()]);
    });
    ["progress-filter-level", "progress-filter-status"].forEach((id) => {
      byId(id).addEventListener("change", () => {
        state.progress.offset = 0;
        loadProgress();
      });
    });
    byId("progress-filter-reset").addEventListener("click", () => {
      byId("progress-filter-level").value = "";
      byId("progress-filter-status").value = "";
      state.progress.offset = 0;
      loadProgress();
    });
    byId("progress-prev").addEventListener("click", () => {
      if (state.progress.offset <= 0) return;
      state.progress.offset = Math.max(
        0,
        state.progress.offset - state.progress.limit
      );
      loadProgress();
    });
    byId("progress-next").addEventListener("click", () => {
      if (state.progress.offset + state.progress.limit >= state.progress.total) return;
      state.progress.offset += state.progress.limit;
      loadProgress();
    });

    const dialog = byId("progress-dialog");
    WG.qsa("[data-progress-close]", dialog).forEach((button) => {
      button.addEventListener("click", () => dialog.close());
    });
    byId("progress-form").addEventListener("submit", submitProgress);

    byId("quiz-form").addEventListener("submit", submitQuiz);
    byId("quiz-refresh-btn").addEventListener("click", loadQuiz);
    byId("quiz-filter-level").addEventListener("change", () => {
      state.quiz.offset = 0;
      loadQuiz();
    });
    byId("quiz-filter-reset").addEventListener("click", () => {
      byId("quiz-filter-level").value = "";
      state.quiz.offset = 0;
      loadQuiz();
    });
    byId("quiz-prev").addEventListener("click", () => {
      if (state.quiz.offset <= 0) return;
      state.quiz.offset = Math.max(0, state.quiz.offset - state.quiz.limit);
      loadQuiz();
    });
    byId("quiz-next").addEventListener("click", () => {
      if (state.quiz.offset + state.quiz.limit >= state.quiz.total) return;
      state.quiz.offset += state.quiz.limit;
      loadQuiz();
    });
  }

  function init() {
    bindEvents();
    updatePassScore(70);
    Promise.all([loadLevelSummary(), loadProgress()]);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();

/* Tahap 8: jalur belajar berbasis audit/kuis */
(function () {
  const WG = window.WG;
  if (!WG) return;
  function byId(id){return document.getElementById(id);} 
  async function loadPath(){
    const list = byId('learning-path-list');
    const summary = byId('learning-path-summary');
    const note = byId('learning-path-note');
    if(!list) return;
    WG.clear(list);
    try {
      const res = await WG.api('GET','/api/learning/path');
      const d = res.data || {};
      const mods = d.modules || [];
      if(summary) summary.textContent = `Selesai ${d.progress_summary.completed}/${d.progress_summary.total} (${d.progress_summary.percent}%)`;
      if(note) {
        const b = d.based_on || {};
        note.textContent = `Berdasarkan audit terbaru: ${b.latest_audit_score ?? 'belum ada'}, skor kuis terakhir: ${b.latest_quiz_score ?? 'belum ada'}. ${d.note || ''}`;
      }
      mods.forEach((m)=>{
        const row=document.createElement('div'); row.className='event-mini-row';
        const ic=document.createElement('span'); ic.className='event-severity ' + (m.status==='completed'?'event-severity-info':m.recommended?'event-severity-warning':'event-severity-neutral');
        ic.appendChild(WG.icon(m.status==='completed'?'check':m.recommended?'alert':'info',16)); row.appendChild(ic);
        const main=document.createElement('div'); main.className='event-mini-main';
        const title=document.createElement('div'); title.className='event-mini-title';
        title.appendChild(WG.text('span','',m.title));
        title.appendChild(WG.badge(m.level, m.level==='lanjutan'?'violet':m.level==='menengah'?'warning':'info'));
        title.appendChild(WG.badge(m.status==='completed'?'Selesai':m.status==='in_progress'?'Sedang berjalan':'Belum mulai', m.status==='completed'?'success':m.status==='in_progress'?'warning':'neutral'));
        if(m.recommended) title.appendChild(WG.badge('Direkomendasikan','danger'));
        main.appendChild(title);
        main.appendChild(WG.text('div','event-mini-message', m.description + ' Alasan: ' + m.why));
        row.appendChild(main); list.appendChild(row);
      });
    } catch(err) {
      if(note) note.textContent = 'Gagal memuat jalur belajar: ' + (err.message||'error');
    }
  }
  if(document.readyState==='loading') document.addEventListener('DOMContentLoaded', loadPath); else loadPath();
})();
