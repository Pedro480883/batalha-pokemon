(() => {
  const $ = (sel) => document.querySelector(sel);

  const clone = (x) => JSON.parse(JSON.stringify(x));

  const state = {
    target: "player",
    catalogOffset: 0,
    catalogLimit: 24,
    playerTeam: [],
    foeTeam: [],
    pendingDetail: null,
    battle: null,
  };

  function teamSize() {
    return parseInt($("#team-size").value, 10) || 1;
  }

  function showToast(msg) {
    const t = $("#toast");
    t.textContent = msg;
    t.classList.remove("hidden");
    clearTimeout(showToast._tm);
    showToast._tm = setTimeout(() => t.classList.add("hidden"), 2600);
  }

  function fallbackSprite(id) {
    return `https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/${id}.png`;
  }

  async function fetchJSON(url, opts = {}) {
    const r = await fetch(url, {
      ...opts,
      headers: { Accept: "application/json", ...(opts.headers || {}) },
    });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(data.error || r.statusText);
    return data;
  }

  function renderSlots() {
    const sp = $("#slots-player");
    const sf = $("#slots-foe");
    sp.innerHTML = "";
    sf.innerHTML = "";
    const n = teamSize();
    const fill = (container, team, side) => {
      team.forEach((mon, idx) => {
        const d = document.createElement("div");
        d.className = "slot";
        const img = document.createElement("img");
        img.src = mon.sprite || fallbackSprite(mon.id);
        img.alt = mon.name;
        img.onerror = () => {
          img.src = fallbackSprite(mon.id);
        };
        const rm = document.createElement("button");
        rm.type = "button";
        rm.className = "rm";
        rm.textContent = "×";
        rm.title = "Remover";
        rm.addEventListener("click", (e) => {
          e.stopPropagation();
          team.splice(idx, 1);
          renderSlots();
          updateStartButton();
        });
        d.append(img, rm);
        container.append(d);
      });
      for (let i = team.length; i < n; i++) {
        const ph = document.createElement("div");
        ph.className = "slot";
        ph.style.opacity = "0.35";
        ph.style.borderStyle = "dashed";
        container.append(ph);
      }
    };
    fill(sp, state.playerTeam, "player");
    fill(sf, state.foeTeam, "foe");
  }

  function updateStartButton() {
    const n = teamSize();
    const ok =
      state.playerTeam.length === n && state.foeTeam.length === n;
    $("#btn-start").disabled = !ok;
  }

  async function loadCatalog() {
    const meta = $("#catalog-meta");
    const grid = $("#catalog");
    meta.textContent = "Carregando…";
    grid.innerHTML = "";
    try {
      const data = await fetchJSON(
        `/api/catalog?offset=${state.catalogOffset}&limit=${state.catalogLimit}`
      );
      const total = data.total || 0;
      meta.textContent = `${state.catalogOffset + 1}–${Math.min(
        state.catalogOffset + data.items.length,
        total
      )} de ~${total}`;
      $("#btn-prev").disabled = state.catalogOffset <= 0;
      $("#btn-next").disabled = !data.has_next;

      data.items.forEach((item) => {
        const card = document.createElement("button");
        card.type = "button";
        card.className = "card";
        card.dataset.id = item.id;
        const img = document.createElement("img");
        img.src = item.artwork;
        img.alt = item.name;
        img.loading = "lazy";
        img.onerror = () => {
          img.src = fallbackSprite(item.id);
        };
        const cap = document.createElement("div");
        cap.className = "cap";
        cap.textContent = item.name.replace(/-/g, " ");
        card.append(img, cap);
        card.addEventListener("click", () => openDetail(item.id, item.name));
        grid.append(card);
      });
    } catch (e) {
      meta.textContent = "Erro ao carregar.";
      showToast(String(e.message || e));
    }
  }

  async function openDetail(id, nameHint) {
    const modal = $("#detail-modal");
    modal.classList.remove("hidden");
    $("#modal-title").textContent = "…";
    $("#modal-types").innerHTML = "";
    $("#modal-def").textContent = "Carregando…";
    $("#modal-atk").textContent = "";
    $("#modal-moves").innerHTML = "";
    $("#modal-art").src = "";
    try {
      const d = await fetchJSON(`/api/pokemon/${id}`);
      state.pendingDetail = d;
      $("#modal-title").textContent = d.display_name;
      $("#modal-types").innerHTML = d.types
        .map((t) => `<span class="pill">${t}</span>`)
        .join("");
      const def = d.defense;
      $("#modal-def").textContent = [
        def.weak_to.length
          ? `Sofre muito de: ${def.weak_to.join(", ")}.`
          : "Nenhum tipo em destaque (super efetivo).",
        def.resists.length ? `Resiste a: ${def.resists.join(", ")}.` : "",
        def.immune.length ? `Imune a: ${def.immune.join(", ")}.` : "",
      ]
        .filter(Boolean)
        .join(" ");
      const of = d.offense;
      $("#modal-atk").textContent = [
        of.super_effective.length
          ? `STAB forte em: ${of.super_effective.join(", ")}.`
          : "STAB super efetivo: varia pelo golpe.",
        of.not_very.length ? `STAB fraco em: ${of.not_very.join(", ")}.` : "",
        of.immune.length ? `STAB sem efeito em: ${of.immune.join(", ")}.` : "",
      ]
        .filter(Boolean)
        .join(" ");
      const ul = $("#modal-moves");
      (d.moves || []).forEach((m) => {
        const li = document.createElement("li");
        li.textContent = `${m.name} [${m.type}] — poder ${m.power}`;
        ul.append(li);
      });
      if (!d.moves || !d.moves.length) {
        const li = document.createElement("li");
        li.textContent = "(Nenhum golpe com poder na API — na batalha usa-se Tackle.)";
        ul.append(li);
      }
      const art = d.sprite || fallbackSprite(d.id);
      $("#modal-art").src = art;
      $("#modal-art").onerror = () => {
        $("#modal-art").src = fallbackSprite(d.id);
      };
    } catch (e) {
      showToast(String(e.message || e));
      modal.classList.add("hidden");
    }
  }

  function addPendingTo(side) {
    const d = state.pendingDetail;
    if (!d || !d.battle) return;
    const team = side === "player" ? state.playerTeam : state.foeTeam;
    const n = teamSize();
    if (team.length >= n) {
      showToast(`Time já tem ${n} Pokémon.`);
      return;
    }
    const copy = clone(d.battle);
    team.push(copy);
    $("#detail-modal").classList.add("hidden");
    state.pendingDetail = null;
    renderSlots();
    updateStartButton();
    showToast(side === "player" ? "Adicionado ao seu time." : "Adicionado ao adversário.");
  }

  async function startBattle() {
    $("#btn-start").disabled = true;
    try {
      const [freshP, freshF] = await Promise.all([
        Promise.all(
          state.playerTeam.map((m) =>
            fetchJSON(`/api/pokemon/${m.name}`).then((d) => clone(d.battle))
          )
        ),
        Promise.all(
          state.foeTeam.map((m) =>
            fetchJSON(`/api/pokemon/${m.name}`).then((d) => clone(d.battle))
          )
        ),
      ]);
      state.playerTeam = freshP;
      state.foeTeam = freshF;
      renderSlots();
      state.battle = {
        playerTeam: clone(freshP),
        foeTeam: clone(freshF),
        playerActive: 0,
        foeActive: 0,
        needPlayerSwitch: false,
        winner: null,
      };
      $("#setup-panel").classList.add("hidden");
      $("#battle-panel").classList.remove("hidden");
      $("#battle-log").innerHTML = "";
      logLine("Batalha iniciada!");
      renderBattle();
    } catch (e) {
      showToast(String(e.message || e));
    } finally {
      $("#btn-start").disabled = false;
      updateStartButton();
    }
  }

  function logLine(text) {
    const p = document.createElement("p");
    p.textContent = text;
    $("#battle-log").prepend(p);
  }

  function activeMon(side) {
    const b = state.battle;
    const team = side === "player" ? b.playerTeam : b.foeTeam;
    const idx = side === "player" ? b.playerActive : b.foeActive;
    return team[idx];
  }

  function renderBattle() {
    const b = state.battle;
    const p = activeMon("player");
    const f = activeMon("foe");
    if (!p || !f) return;

    $("#player-name").textContent = p.name.replace(/-/g, " ");
    $("#foe-name").textContent = f.name.replace(/-/g, " ");
    $("#player-sprite").src = p.sprite || fallbackSprite(p.id);
    $("#foe-sprite").src = f.sprite || fallbackSprite(f.id);
    $("#player-hp-text").textContent = `${p.hp} / ${p.maxHp} HP`;
    $("#foe-hp-text").textContent = `${f.hp} / ${f.maxHp} HP`;
    $("#player-hp-fill").style.width = `${(100 * p.hp) / p.maxHp}%`;
    $("#foe-hp-fill").style.width = `${(100 * f.hp) / f.maxHp}%`;

    const bench = $("#bench-player");
    bench.innerHTML = "";
    if (b.playerTeam.length > 1) {
      b.playerTeam.forEach((mon, idx) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.title = mon.name;
        const im = document.createElement("img");
        im.src = mon.sprite || fallbackSprite(mon.id);
        im.alt = mon.name;
        btn.append(im);
        btn.disabled = mon.hp <= 0;
        if (idx === b.playerActive) btn.classList.add("active");
        btn.addEventListener("click", () => {
          if (b.needPlayerSwitch && mon.hp > 0) {
            switchPlayer(idx);
          } else if (!b.needPlayerSwitch && mon.hp > 0 && idx !== b.playerActive) {
            switchPlayerVoluntary(idx);
          }
        });
        bench.append(btn);
      });
    }

    const movesEl = $("#moves-container");
    movesEl.innerHTML = "";
    const needSw = b.needPlayerSwitch;
    $("#switch-hint").classList.toggle("hidden", !needSw);

    if (!needSw && p.hp > 0) {
      p.moves.forEach((mv, i) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.textContent = `${mv.name} · ${mv.type} · ${mv.power}`;
        btn.addEventListener("click", () => sendTurn(i));
        movesEl.append(btn);
      });
    } else if (needSw) {
      const hint = document.createElement("p");
      hint.className = "muted";
      hint.textContent = "Toque em um Pokémon vivo no banco.";
      movesEl.append(hint);
    }
  }

  async function sendTurn(moveIndex) {
    const b = state.battle;
    if (b.winner || b.needPlayerSwitch) return;
    try {
      const res = await fetchJSON("/api/turn", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          playerTeam: b.playerTeam,
          foeTeam: b.foeTeam,
          playerActive: b.playerActive,
          foeActive: b.foeActive,
          moveIndex,
        }),
      });
      applyBattleResponse(res);
    } catch (e) {
      showToast(String(e.message || e));
    }
  }

  async function switchPlayer(newIdx) {
    const b = state.battle;
    try {
      const res = await fetchJSON("/api/switch-player", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          playerTeam: b.playerTeam,
          foeTeam: b.foeTeam,
          playerActive: b.playerActive,
          foeActive: b.foeActive,
          newPlayerActive: newIdx,
        }),
      });
      applyBattleResponse(res);
    } catch (e) {
      showToast(String(e.message || e));
    }
  }

  /** Troca voluntária fora do “obrigatório” — só atualiza índice local */
  function switchPlayerVoluntary(newIdx) {
    const b = state.battle;
    b.playerActive = newIdx;
    renderBattle();
    logLine(`Você trocou para ${activeMon("player").name.replace(/-/g, " ")}.`);
  }

  function applyBattleResponse(res) {
    const b = state.battle;
    b.playerTeam = res.playerTeam;
    b.foeTeam = res.foeTeam;
    b.playerActive = res.playerActive;
    b.foeActive = res.foeActive;
    b.needPlayerSwitch = !!res.needPlayerSwitch;
    b.winner = res.winner || null;
    (res.logs || []).forEach((line) => logLine(line));
    renderBattle();
    if (b.winner === "player") {
      $("#end-title").textContent = "Você venceu!";
      $("#end-overlay").classList.remove("hidden");
    } else if (b.winner === "foe") {
      $("#end-title").textContent = "Adversário venceu!";
      $("#end-overlay").classList.remove("hidden");
    }
  }

  function resetAll() {
    state.battle = null;
    $("#end-overlay").classList.add("hidden");
    $("#battle-panel").classList.add("hidden");
    $("#setup-panel").classList.remove("hidden");
  }

  $("#btn-target-player").addEventListener("click", () => {
    state.target = "player";
    $("#btn-target-player").classList.add("active");
    $("#btn-target-foe").classList.remove("active");
  });
  $("#btn-target-foe").addEventListener("click", () => {
    state.target = "foe";
    $("#btn-target-foe").classList.add("active");
    $("#btn-target-player").classList.remove("active");
  });

  $("#modal-close").addEventListener("click", () => {
    $("#detail-modal").classList.add("hidden");
  });
  $("#detail-modal").addEventListener("click", (e) => {
    if (e.target.id === "detail-modal") $("#detail-modal").classList.add("hidden");
  });
  $("#modal-add-player").addEventListener("click", () => addPendingTo("player"));
  $("#modal-add-foe").addEventListener("click", () => addPendingTo("foe"));

  $("#btn-prev").addEventListener("click", () => {
    state.catalogOffset = Math.max(
      0,
      state.catalogOffset - state.catalogLimit
    );
    loadCatalog();
  });
  $("#btn-next").addEventListener("click", () => {
    state.catalogOffset += state.catalogLimit;
    loadCatalog();
  });

  $("#team-size").addEventListener("change", () => {
    state.playerTeam = [];
    state.foeTeam = [];
    renderSlots();
    updateStartButton();
  });

  $("#btn-start").addEventListener("click", startBattle);
  $("#btn-reset").addEventListener("click", resetAll);
  $("#end-restart").addEventListener("click", resetAll);

  $("#btn-search").addEventListener("click", async () => {
    const q = $("#search-name").value.trim().toLowerCase().replace(/\s+/g, "-");
    if (!q) return;
    await openDetail(q, q);
  });

  $("#search-name").addEventListener("keydown", (e) => {
    if (e.key === "Enter") $("#btn-search").click();
  });

  loadCatalog();
  renderSlots();
  updateStartButton();
})();
