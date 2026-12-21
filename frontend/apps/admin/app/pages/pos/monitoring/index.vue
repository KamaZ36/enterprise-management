<template>
  <div class="page">
    <h1 class="page__title">Мониторинг касс DoKa</h1>
    <p class="page__subtitle">
      Связь агентов с сервером: heartbeat приходит раз в 5 минут. «На связи» —
      ответ был за последние 10 минут, «Давно не отвечает» — от 10 до 30 минут,
      «Пропал» — больше 30 минут. Страница обновляется автоматически.
    </p>

    <el-alert
      v-if="error"
      :title="error"
      type="error"
      :closable="false"
      show-icon
      class="page__error"
    />

    <div class="summary-grid">
      <div class="summary-card">
        <div class="summary-card__label">Касс DoKa</div>
        <div class="summary-card__value">{{ sourcesCount }}</div>
        <div class="muted">активных: {{ activeSourcesCount }}</div>
      </div>
      <div class="summary-card summary-card--success">
        <div class="summary-card__label">На связи</div>
        <div class="summary-card__value">{{ summary.online }}</div>
        <div class="muted">агентов отвечают</div>
      </div>
      <div class="summary-card summary-card--warning">
        <div class="summary-card__label">Давно не отвечают</div>
        <div class="summary-card__value">{{ summary.stale }}</div>
        <div class="muted">10–30 минут</div>
      </div>
      <div class="summary-card summary-card--danger">
        <div class="summary-card__label">Пропали</div>
        <div class="summary-card__value">{{ summary.offline }}</div>
        <div class="muted">нет связи больше 30 минут</div>
      </div>
      <div class="summary-card">
        <div class="summary-card__label">Ожидают подключения</div>
        <div class="summary-card__value">
          {{ summary.never_connected + summary.no_key }}
        </div>
        <div class="muted">агент ещё не выходил на связь</div>
      </div>
      <div class="summary-card">
        <div class="summary-card__label">Ключ отозван</div>
        <div class="summary-card__value">{{ summary.disabled }}</div>
        <div class="muted">доступ агента отключён</div>
      </div>
      <div class="summary-card" :class="{ 'summary-card--warning': pendingReceiptsCount > 0 }">
        <div class="summary-card__label">Чеки ждут проведения</div>
        <div class="summary-card__value">{{ pendingReceiptsCount }}</div>
        <div class="muted">
          ошибок проведения: {{ errorReceiptsCount }}
        </div>
      </div>
    </div>

    <div class="page__toolbar">
      <el-input
        v-model="search"
        placeholder="Касса, ИДорг, ПК, установка"
        clearable
        style="width: 280px"
      />
      <el-select
        v-model="stateFilter"
        placeholder="Все состояния"
        clearable
        style="width: 220px"
      >
        <el-option
          v-for="(label, value) in STATE_LABELS"
          :key="value"
          :label="label"
          :value="value"
        />
      </el-select>
      <el-button :loading="pending" @click="load()">Обновить</el-button>
      <span class="muted toolbar-note">
        <template v-if="loadedAt">Обновлено в {{ loadedAt }} · </template>
        автообновление каждые 30 с
      </span>
    </div>

    <el-card shadow="never">
      <el-table
        :data="filteredRows"
        v-loading="pending"
        row-key="key"
        empty-text="Кассы DoKa пока не зарегистрированы"
      >
        <el-table-column label="Касса" min-width="230">
          <template #default="{ row }">
            <div>
              {{ row.source.name }}
              <el-tag
                v-if="!row.source.is_active"
                size="small"
                type="info"
                effect="light"
                class="tag"
              >
                отключена
              </el-tag>
            </div>
            <div class="muted">{{ row.source.org_unit_name ?? "склад не найден" }}</div>
            <div class="muted mono">{{ row.source.doka_org_id }}</div>
          </template>
        </el-table-column>

        <el-table-column label="ПК / агент" min-width="190">
          <template #default="{ row }">
            <template v-if="row.agent">
              <div>{{ row.agent.hostname ?? "—" }}</div>
              <div class="muted mono">{{ row.agent.install_id ?? "привяжется при запросе" }}</div>
              <div class="muted">версия {{ row.agent.version ?? "—" }}</div>
            </template>
            <span v-else class="muted">Агент ещё не выдан</span>
          </template>
        </el-table-column>

        <el-table-column label="Связь" width="170">
          <template #default="{ row }">
            <el-tag :type="stateType(row.state)" size="small">
              {{ STATE_LABELS[row.state] ?? row.state }}
            </el-tag>
            <div
              v-if="row.agent && row.agent.status === 'error'"
              class="muted status-error"
            >
              агент сообщает об ошибке
            </div>
          </template>
        </el-table-column>

        <el-table-column label="Последний ответ" width="165">
          <template #default="{ row }">
            <template v-if="row.agent?.last_seen_at">
              <div>{{ formatDate(row.agent.last_seen_at) }}</div>
              <div class="muted">
                {{ minutesAgo(row.agent.last_seen_at, snapshot?.server_time) }}
              </div>
            </template>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>

        <el-table-column label="Последний обмен" width="165">
          <template #default="{ row }">
            <template v-if="row.agent?.last_success_at">
              <div>{{ formatDate(row.agent.last_success_at) }}</div>
              <div class="muted">
                {{ minutesAgo(row.agent.last_success_at, snapshot?.server_time) }}
              </div>
            </template>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>

        <el-table-column label="Последний чек" width="165">
          <template #default="{ row }">
            <template v-if="row.source.receipts.last_receipt_at">
              <div>{{ formatDate(row.source.receipts.last_receipt_at) }}</div>
              <div class="muted">
                {{ minutesAgo(row.source.receipts.last_receipt_at, snapshot?.server_time) }}
              </div>
            </template>
            <span v-else class="muted">чеков ещё нет</span>
          </template>
        </el-table-column>

        <el-table-column label="Чеки" min-width="190">
          <template #default="{ row }">
            <div>Всего: {{ row.source.receipts.total }}</div>
            <div class="muted receipt-breakdown">
              <span v-if="row.source.receipts.needs_mapping">
                без пары: {{ row.source.receipts.needs_mapping }}
              </span>
              <span v-if="row.source.receipts.ready">
                готовы: {{ row.source.receipts.ready }}
              </span>
              <span v-if="row.source.receipts.needs_stock">
                нет остатка: {{ row.source.receipts.needs_stock }}
              </span>
              <span v-if="row.source.receipts.failed" class="error-text">
                ошибок: {{ row.source.receipts.failed }}
              </span>
            </div>
          </template>
        </el-table-column>

        <el-table-column label="Очередь" width="85" align="center">
          <template #default="{ row }">
            {{ row.agent ? row.agent.pending_receipts : "—" }}
          </template>
        </el-table-column>

        <el-table-column label="Ошибка" min-width="220">
          <template #default="{ row }">
            <span v-if="row.agent?.last_error" class="error-text">
              {{ row.agent.last_error }}
            </span>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import type { components } from "@md/api-client";

import { CAN } from "~/utils/access";

definePageMeta({ permissions: CAN.posMonitoringOpen });

type PosMonitoring = components["schemas"]["PosMonitoringSchema"];
type MonitoringSource = components["schemas"]["PosMonitoringSourceSchema"];
type MonitoringAgent = components["schemas"]["PosMonitoringAgentSchema"];

type MonitoringRow = {
  key: string;
  source: MonitoringSource;
  agent: MonitoringAgent | null;
  state: string;
};

const STATE_LABELS: Record<string, string> = {
  online: "На связи",
  stale: "Давно не отвечает",
  offline: "Пропал",
  never_connected: "Ожидает подключения",
  disabled: "Ключ отозван",
  no_key: "Ключ не выдан",
};

const STATE_ORDER: Record<string, number> = {
  offline: 0,
  stale: 1,
  never_connected: 2,
  no_key: 2,
  disabled: 3,
  online: 4,
};

const api = useApi();

const snapshot = ref<PosMonitoring | null>(null);
const pending = ref(false);
const inFlight = ref(false);
const error = ref("");
const loadedAt = ref("");
const search = ref("");
const stateFilter = ref<string | null>(null);

let timer: ReturnType<typeof setInterval> | null = null;

const rows = computed<MonitoringRow[]>(() => {
  const sources = snapshot.value?.sources ?? [];
  const result: MonitoringRow[] = [];

  for (const source of sources) {
    if (!source.agents.length) {
      result.push({
        key: `${source.id}:none`,
        source,
        agent: null,
        state: "no_key",
      });
      continue;
    }

    for (const agent of source.agents) {
      result.push({
        key: agent.id,
        source,
        agent,
        state: agent.connection_state,
      });
    }
  }

  return result;
});

type SummaryCounts = {
  online: number;
  stale: number;
  offline: number;
  never_connected: number;
  no_key: number;
  disabled: number;
};

const summary = computed<SummaryCounts>(() => {
  const counts: SummaryCounts = {
    online: 0,
    stale: 0,
    offline: 0,
    never_connected: 0,
    no_key: 0,
    disabled: 0,
  };

  for (const row of rows.value) {
    if (row.state in counts) {
      counts[row.state as keyof SummaryCounts] += 1;
    }
  }

  return counts;
});

const sourcesCount = computed(() => snapshot.value?.sources.length ?? 0);
const activeSourcesCount = computed(
  () => snapshot.value?.sources.filter((source) => source.is_active).length ?? 0,
);

const pendingReceiptsCount = computed(() =>
  (snapshot.value?.sources ?? []).reduce(
    (sum, source) =>
      sum +
      source.receipts.needs_mapping +
      source.receipts.ready +
      source.receipts.needs_stock,
    0,
  ),
);

const errorReceiptsCount = computed(() =>
  (snapshot.value?.sources ?? []).reduce(
    (sum, source) => sum + source.receipts.failed,
    0,
  ),
);

const filteredRows = computed<MonitoringRow[]>(() => {
  const query = search.value.trim().toLowerCase();

  return rows.value
    .filter((row) => {
      if (stateFilter.value && row.state !== stateFilter.value) {
        return false;
      }
      if (!query) {
        return true;
      }

      const haystack = [
        row.source.name,
        row.source.doka_org_id,
        row.source.org_unit_name ?? "",
        row.agent?.hostname ?? "",
        row.agent?.install_id ?? "",
      ]
        .join(" ")
        .toLowerCase();

      return haystack.includes(query);
    })
    .sort(
      (left, right) =>
        (STATE_ORDER[left.state] ?? 99) - (STATE_ORDER[right.state] ?? 99) ||
        left.source.name.localeCompare(right.source.name, "ru"),
    );
});

function stateType(state: string): "success" | "warning" | "danger" | "info" {
  if (state === "online") return "success";
  if (state === "stale") return "warning";
  if (state === "offline") return "danger";
  return "info";
}

function formatDate(value: string): string {
  return new Date(value).toLocaleString("ru-RU", {
    dateStyle: "short",
    timeStyle: "short",
  });
}

function minutesAgo(value: string | null, now: string | undefined): string {
  if (!value) return "—";

  const base = now ? new Date(now).getTime() : Date.now();
  const minutes = Math.max(0, Math.floor((base - new Date(value).getTime()) / 60000));

  if (minutes < 1) return "только что";
  if (minutes < 60) return `${minutes} мин назад`;

  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours} ч назад`;

  return `${Math.floor(hours / 24)} дн назад`;
}

function reasonOf(status: number, body: unknown, fallback: string): string {
  const message = (body as { message?: string } | undefined)?.message;
  if (message) return message;
  if (status === 403) return "Нет прав на просмотр мониторинга";
  if (status === 422) return "Проверьте параметры запроса";
  return `${fallback}: ${status}`;
}

async function load(silent = false): Promise<void> {
  if (inFlight.value) {
    return;
  }

  inFlight.value = true;
  if (!silent) {
    pending.value = true;
  }

  try {
    const { data, response } = await api.GET("/api/pos/monitoring", {});

    if (!response.ok || !data) {
      throw new Error(
        reasonOf(response.status, null, "Не удалось загрузить мониторинг"),
      );
    }

    snapshot.value = data;
    error.value = "";
    loadedAt.value = new Date().toLocaleTimeString("ru-RU", {
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    });
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : "Ошибка загрузки";
  } finally {
    inFlight.value = false;
    if (!silent) {
      pending.value = false;
    }
  }
}

onMounted(async () => {
  await load();
  timer = setInterval(() => {
    if (document.visibilityState === "visible") {
      void load(true);
    }
  }, 30000);
});

onBeforeUnmount(() => {
  if (timer !== null) {
    clearInterval(timer);
    timer = null;
  }
});
</script>

<style scoped>
.summary-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(165px, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}

.summary-card {
  background: #fff;
  border: 1px solid var(--md-border);
  border-radius: 8px;
  padding: 12px 14px;
}

.summary-card--success {
  border-left: 3px solid #67c23a;
}

.summary-card--warning {
  border-left: 3px solid #e6a23c;
}

.summary-card--danger {
  border-left: 3px solid #f56c6c;
}

.summary-card__label {
  color: #6b7280;
  font-size: 12px;
}

.summary-card__value {
  font-size: 24px;
  font-weight: 600;
  line-height: 1.3;
  margin: 2px 0;
}

.muted {
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.mono {
  font-family: monospace;
}

.tag {
  margin-left: 6px;
}

.toolbar-note {
  margin-left: 4px;
}

.status-error {
  margin-top: 4px;
  line-height: 1.3;
}

.receipt-breakdown {
  display: flex;
  flex-wrap: wrap;
  gap: 2px 8px;
  margin-top: 2px;
}

.error-text {
  color: var(--el-color-danger);
}
</style>
