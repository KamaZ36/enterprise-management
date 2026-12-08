<template>
  <div class="page">
    <NuxtLink to="/production/orders" class="back">← Задания</NuxtLink>

    <el-skeleton v-if="pending" :rows="5" animated />

    <template v-else-if="order">
      <h1 class="page__title">
        <template v-if="order.tech_card_code">
          Задание {{ order.tech_card_code }} v{{ order.tech_card_version }}
        </template>
        <template v-else>Задание без техкарты</template>
        <el-tag :type="STATUS_TYPES[order.status] ?? 'info'" effect="light">
          {{ STATUS_TITLES[order.status] ?? order.status }}
        </el-tag>
      </h1>

      <p class="muted">
        {{ order.location_name ?? "Цех" }}
        · производство {{ formatTime(order.occurred_at) }}
        <template v-if="order.tech_card_id">
          · закладок {{ formatQuantity(order.batch_count) }}
        </template>
        · создано {{ formatTime(order.created_at) }}
        <template v-if="order.posted_at">
          · проведено {{ formatTime(order.posted_at) }}
        </template>
      </p>

      <p v-if="order.comment" class="muted">{{ order.comment }}</p>

      <h3 class="group">
        Входы
        <el-button
          v-if="editable"
          link
          type="primary"
          class="group__action"
          @click="toggleRefineInputs"
        >
          {{ refineInputs ? "Списать по норме" : "Уточнить расход" }}
        </el-button>
        <el-button
          v-if="editable && can('production.order.manage')"
          link
          type="primary"
          class="group__action"
          @click="openAdd"
        >
          Добавить вход
        </el-button>
      </h3>

      <div v-if="addOpen" class="add-line">
        <el-select
          v-model="addForm.nomenclature_id"
          filterable
          placeholder="Позиция"
          :loading="addLoading"
          class="add-line__name"
        >
          <el-option
            v-for="item in addOptions"
            :key="item.id"
            :label="`${item.name} · ${item.sku}`"
            :value="item.id"
          />
        </el-select>
        <el-input
          v-model="addForm.quantity"
          class="add-line__qty"
          placeholder="Количество"
        />
        <el-button type="primary" :loading="adding" @click="submitComponent">
          Добавить
        </el-button>
        <el-button text @click="addOpen = false">Отмена</el-button>
      </div>

      <el-table :data="components" border>
        <el-table-column label="Позиция">
          <template #default="{ row }">
            {{ row.nomenclature_name ?? "—" }}
          </template>
        </el-table-column>
        <el-table-column label="Партия" width="240">
          <template #default="{ row }">
            <template v-if="row.is_stock_tracked === false">
              <span class="muted">без склада</span>
            </template>
            <el-select
              v-else-if="editable"
              :model-value="selectedLots[row.id]"
              clearable
              filterable
              size="small"
              placeholder="Не указана"
              style="width: 100%"
              @update:model-value="setLot(row.id, $event)"
            >
              <el-option
                v-for="lot in row.available_lots ?? []"
                :key="lot.id"
                :label="lotLabel(lot)"
                :value="lot.id"
              />
            </el-select>
            <span v-else>{{ row.lot_code ?? "—" }}</span>
          </template>
        </el-table-column>
        <el-table-column label="Цена" width="150" align="right">
          <template #default="{ row }">
            <span v-if="row.unit_cost === null || row.unit_cost === undefined">
              —
            </span>
            <span v-else>{{ formatKopecks(row.unit_cost) }}</span>
            <div
              v-if="row.lot_id && row.unit_cost !== null && row.unit_cost !== undefined"
              class="muted"
            >
              по партии
            </div>
            <div
              v-else-if="row.is_stock_tracked !== false && row.unit_cost !== null && row.unit_cost !== undefined"
              class="muted"
            >
              средняя
            </div>
          </template>
        </el-table-column>
        <el-table-column label="Норма" width="140" align="right">
          <template #default="{ row }">{{ formatQuantity(row.planned_quantity) }}</template>
        </el-table-column>
        <el-table-column label="Факт" width="200">
          <template #default="{ row }">
            <el-input-number
              v-if="editable && refineInputs"
              :model-value="actuals[row.id] ?? undefined"
              :min="0"
              :step="1"
              :precision="3"
              size="small"
              style="width: 100%"
              @update:model-value="setActual(row.id, $event)"
            />
            <span v-else-if="editable">
              {{ formatQuantity(actuals[row.id] ?? row.planned_quantity) }}
            </span>
            <span v-else>{{ formatQuantity(row.actual_quantity) }}</span>
          </template>
        </el-table-column>
      </el-table>

      <h3 class="group">Выходы</h3>
      <el-table :data="outputs" border>
        <el-table-column label="Позиция">
          <template #default="{ row }">
            {{ row.nomenclature_name ?? "—" }}
            <el-tag
              v-if="row.output_kind === 'by_product'"
              size="small"
              type="info"
              effect="plain"
            >
              попутный
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="Норма" width="140" align="right">
          <template #default="{ row }">{{ formatQuantity(row.planned_quantity) }}</template>
        </el-table-column>
        <el-table-column label="Факт, обязательно" width="200">
          <template #default="{ row }">
            <el-input-number
              v-if="editable"
              :model-value="actuals[row.id] ?? undefined"
              :min="0"
              :step="1"
              :precision="3"
              size="small"
              placeholder="Сколько получилось"
              style="width: 100%"
              @update:model-value="setActual(row.id, $event)"
            />
            <span v-else>{{ formatQuantity(row.actual_quantity) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="Годен до" width="180">
          <template #default="{ row }">
            <el-date-picker
              v-if="editable"
              :model-value="expiries[row.id]"
              type="date"
              value-format="YYYY-MM-DD"
              size="small"
              placeholder="Не указан"
              style="width: 100%"
              @update:model-value="setExpiry(row.id, $event)"
            />
            <span v-else>{{ row.expires_at ? formatDate(row.expires_at) : "—" }}</span>
          </template>
        </el-table-column>
        <el-table-column label="Партия" min-width="240">
          <template #default="{ row }">
            <span v-if="row.lot_code">{{ row.lot_code }}</span>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="Себестоимость" width="170" align="right">
          <template #default="{ row }">
            {{ row.cost === null ? "—" : formatKopecks(row.cost) }}
          </template>
        </el-table-column>
        <el-table-column label="За кг" width="140" align="right">
          <template #default="{ row }">{{ unitCost(row) }}</template>
        </el-table-column>
      </el-table>

      <h3 class="group">Потери</h3>
      <p v-if="editable" class="muted">
        <template v-if="outputsFilled">
          Потери: <strong>{{ formatQuantity(liveLosses) }}</strong> — разница
          «фактический расход сырья минус фактический выход».
        </template>
        <template v-else>
          Укажите фактический выход — потери посчитаются автоматически.
        </template>
      </p>
      <template v-else>
        <p v-if="!losses.length" class="muted">
          Потери не рассчитаны.
        </p>
        <el-table v-else :data="losses" border>
          <el-table-column label="Вид">
            <template #default="{ row }">
              {{ LOSS_TITLES[row.loss_kind] ?? "Не классифицировано" }}
            </template>
          </el-table-column>
          <el-table-column label="Норма" width="140" align="right">
            <template #default="{ row }">{{ formatQuantity(row.planned_quantity) }}</template>
          </el-table-column>
          <el-table-column label="Факт" width="140" align="right">
            <template #default="{ row }">{{ formatQuantity(row.actual_quantity) }}</template>
          </el-table-column>
        </el-table>
      </template>

      <h3 class="group">ВетИС</h3>
      <el-form label-position="top">
        <el-row :gutter="16">
          <el-col :span="8">
            <el-form-item label="Статус">
              <el-select v-model="vetis.status" style="width: 100%">
                <el-option label="Не указано" value="not_specified" />
                <el-option
                  label="ВСД нет (домашний производитель)"
                  value="no_vsd"
                />
                <el-option label="Введено вручную" value="manual" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col v-if="vetis.status === 'manual'" :span="16">
            <el-form-item label="Идентификатор производственной операции">
              <el-input
                v-model="vetis.operation_id"
                placeholder="GUID операции в Меркурии"
              />
            </el-form-item>
          </el-col>
          <el-col v-if="vetis.status === 'no_vsd'" :span="16">
            <el-form-item label="Причина отсутствия ВСД">
              <el-input
                v-model="vetis.no_vsd_reason"
                placeholder="например, домашний производитель"
              />
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>

      <el-table
        v-if="vetis.status === 'manual' && outputs.length"
        :data="outputs"
        border
        size="small"
      >
        <el-table-column label="Выход">
          <template #default="{ row }">
            {{ row.nomenclature_name ?? "—" }}
          </template>
        </el-table-column>
        <el-table-column label="Номер производственного ВСД">
          <template #default="{ row }">
            <el-input
              v-model="outputVetisLine(row.id).vsd_number"
              placeholder="ВСД-..."
            />
          </template>
        </el-table-column>
        <el-table-column label="GUID производственного ВСД">
          <template #default="{ row }">
            <el-input
              v-model="outputVetisLine(row.id).vsd_guid"
              placeholder="GUID"
            />
          </template>
        </el-table-column>
        <el-table-column label="Номер партии (batchID)">
          <template #default="{ row }">
            <el-input
              v-model="outputVetisLine(row.id).batch_id"
              placeholder="BATCH-..."
            />
          </template>
        </el-table-column>
      </el-table>

      <div class="actions">
        <el-button
          v-if="can('production.order.manage')"
          :loading="savingVetis"
          @click="saveVetis"
        >
          Сохранить ВетИС
        </el-button>
        <el-tag v-if="order.vetis_entered_at" type="info" effect="plain">
          введено {{ formatTime(order.vetis_entered_at) }}
        </el-tag>
      </div>

      <el-alert
        v-if="error"
        :title="error"
        type="error"
        :closable="false"
        show-icon
        class="alert"
      />

      <p v-if="finishHint" class="hint">{{ finishHint }}</p>

      <div class="actions">
        <el-button
          v-if="editable && can('production.order.manage')"
          :loading="saving"
          @click="saveActuals"
        >
          Сохранить факт
        </el-button>
        <el-button
          v-if="editable && can('production.order.post')"
          type="primary"
          :loading="posting"
          :disabled="!canFinish"
          @click="askPostOrder"
        >
          Завершить производство
        </el-button>
        <el-button
          v-if="order.status === 'posted' && can('production.order.post')"
          :loading="unposting"
          @click="askUnpostOrder"
        >
          Отменить проведение
        </el-button>
        <el-button
          v-if="editable && can('production.order.manage')"
          type="danger"
          plain
          :loading="cancelling"
          @click="cancelOrder"
        >
          Отменить
        </el-button>
      </div>
    </template>

    <el-empty v-else description="Задание не найдено" />
  </div>
</template>

<script setup lang="ts">
import type { components } from "@md/api-client";
import { formatKopecks } from "@md/money";

import { CAN } from "~/utils/access";

definePageMeta({ permissions: CAN.productionOrdersOpen });

type ProductionOrderDetail =
  components["schemas"]["ProductionOrderDetailSchema"];
type ProductionOrderLine =
  components["schemas"]["ProductionOrderLineSchema"];
type Nomenclature = components["schemas"]["NomenclatureSchema"];
type ProductionOrderLot =
  components["schemas"]["ProductionOrderLotSchema"];
type ProductionVetisStatus = components["schemas"]["VetisStatus"];

const STATUS_TITLES: Record<string, string> = {
  draft: "Черновик",
  posted: "Проведено",
  cancelled: "Отменено",
};

const STATUS_TYPES: Record<string, "success" | "warning" | "info" | "danger"> = {
  draft: "info",
  posted: "success",
  cancelled: "danger",
};

const LOSS_TITLES: Record<string, string> = {
  shrinkage: "Усушка",
  cooking: "Ужарка и уварка",
  trimming: "Зачистка, жиловка",
  defrost: "Дефростация",
  defect: "Брак",
};

import { ElMessage } from "element-plus";

const api = useApi();
const route = useRoute();
const { can } = useCurrentUser();
const { confirm } = useConfirm();

const orderId = String(route.params.id);
const order = ref<ProductionOrderDetail | null>(null);
const pending = ref(false);
const saving = ref(false);
const posting = ref(false);
const unposting = ref(false);
const cancelling = ref(false);
const error = ref("");
const addOpen = ref(false);
const addLoading = ref(false);
const adding = ref(false);
const addOptions = ref<Nomenclature[]>([]);
const addForm = reactive({ nomenclature_id: "", quantity: "" });
const actuals = reactive<Record<string, number | null>>({});
const selectedLots = reactive<Record<string, string | null>>({});
const expiries = reactive<Record<string, string | null>>({});
const refineInputs = ref(false);
const savingVetis = ref(false);
const vetis = reactive({
  status: "not_specified" as ProductionVetisStatus,
  operation_id: "",
  no_vsd_reason: "",
});
const outputVetis = reactive<
  Record<string, { vsd_number: string; vsd_guid: string; batch_id: string }>
>({});

const editable = computed(() => order.value?.status === "draft");
const components = computed(() => byRole("component"));
const outputs = computed(() => byRole("output"));
const losses = computed(() => byRole("loss"));

const inputsTotal = computed(() =>
  components.value.reduce(
    (total, line) => total + Number(actuals[line.id] ?? 0),
    0,
  ),
);
const outputsTotal = computed(() =>
  outputs.value.reduce(
    (total, line) => total + Number(actuals[line.id] ?? 0),
    0,
  ),
);
const outputsFilled = computed(
  () =>
    outputs.value.length > 0 &&
    outputs.value.every(
      (line) => actuals[line.id] !== null && actuals[line.id] !== undefined,
    ) &&
    outputsTotal.value > 0,
);
const liveLosses = computed(() => inputsTotal.value - outputsTotal.value);

const finishHint = computed(() => {
  if (!editable.value) {
    return "";
  }
  if (!outputs.value.length) {
    return "В техкарте нет выходов — завершить производство нельзя.";
  }
  if (!outputsFilled.value) {
    return "Укажите фактическое количество по каждому выходу — без этого завершить производство нельзя.";
  }
  if (liveLosses.value < 0) {
    return "Выход больше расхода сырья — проверьте количества.";
  }

  return "";
});
const canFinish = computed(() => editable.value && !finishHint.value);

function byRole(role: string): ProductionOrderLine[] {
  return order.value?.lines.filter((line) => line.role === role) ?? [];
}

function unitCost(row: Record<string, unknown>): string {
  const cost = row.cost as number | null | undefined;
  const quantity = Number(row.actual_quantity ?? 0);

  if (cost === null || cost === undefined || quantity <= 0) {
    return "—";
  }

  return `${formatKopecks(Math.round(cost / quantity))}/кг`;
}

function formatQuantity(value: string | number): string {
  const numeric = Number(value);

  return Number.isNaN(numeric)
    ? String(value)
    : numeric.toLocaleString("ru-RU", { maximumFractionDigits: 3 });
}

function formatTime(value: string): string {
  return new Date(value).toLocaleString("ru-RU", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function formatDate(value: string): string {
  return new Date(value).toLocaleDateString("ru-RU", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  });
}

function lotLabel(lot: ProductionOrderLot): string {
  const expiry = lot.expires_at ? ` · до ${formatDate(lot.expires_at)}` : "";
  const price =
    lot.unit_cost === null || lot.unit_cost === undefined
      ? ""
      : ` · ${formatKopecks(Math.round(Number(lot.unit_cost) * 100))}`;

  return `${lot.code} · ${formatQuantity(lot.quantity)}${expiry}${price}`;
}

function setLot(lineId: string, value: string | null | undefined): void {
  selectedLots[lineId] = value || null;
}

function setExpiry(lineId: string, value: string | null | undefined): void {
  expiries[lineId] = value || null;
}

function setActual(lineId: string, value: number | null | undefined): void {
  actuals[lineId] = value === null || value === undefined ? null : Number(value);
}

function fillActuals(): void {
  // Пока выход не введён ни разу, все поля показываются пустыми. Если хоть
  // один выход заполнен, показываем введённые значения — включая нули.
  const outputsStarted = (order.value?.lines ?? []).some(
    (line) => line.role === "output" && Number(line.actual_quantity) > 0,
  );

  for (const line of order.value?.lines ?? []) {
    const actual = Number(line.actual_quantity);
    const empty = line.role === "output" && !outputsStarted;

    actuals[line.id] = empty ? null : actual;
    selectedLots[line.id] = line.lot_id ?? null;
    expiries[line.id] = line.expires_at ?? null;
  }
}

function toggleRefineInputs(): void {
  refineInputs.value = !refineInputs.value;

  if (!refineInputs.value) {
    for (const line of components.value) {
      actuals[line.id] = Number(line.planned_quantity);
    }
  }
}

function outputVetisLine(lineId: string): {
  vsd_number: string;
  vsd_guid: string;
  batch_id: string;
} {
  let line = outputVetis[lineId];

  if (!line) {
    line = { vsd_number: "", vsd_guid: "", batch_id: "" };
    outputVetis[lineId] = line;
  }

  return line;
}

function fillVetis(): void {
  vetis.status = order.value?.vetis_status ?? "not_specified";
  vetis.operation_id = order.value?.vetis_operation_id ?? "";
  vetis.no_vsd_reason = order.value?.vetis_no_vsd_reason ?? "";

  for (const line of order.value?.lines ?? []) {
    outputVetis[line.id] = {
      vsd_number: line.vetis_production_vsd_number ?? "",
      vsd_guid: line.vetis_production_vsd_guid ?? "",
      batch_id: line.vetis_batch_id ?? "",
    };
  }
}

function messageOf(failure: unknown, fallback: string): string {
  const payload = failure as { message?: string } | undefined;

  return payload?.message ?? fallback;
}

function showError(message: string): void {
  error.value = message;
  ElMessage.error(message);
}

async function load(): Promise<void> {
  pending.value = true;
  error.value = "";

  try {
    const { data, response } = await api.GET(
      "/api/production/orders/{order_id}",
      { params: { path: { order_id: orderId } } },
    );

    order.value = response.ok && data ? data : null;
    fillActuals();
    fillVetis();
  } finally {
    pending.value = false;
  }
}

async function openAdd(): Promise<void> {
  addForm.nomenclature_id = "";
  addForm.quantity = "";
  addOpen.value = true;

  if (addOptions.value.length) {
    return;
  }

  addLoading.value = true;

  try {
    const { data, response } = await api.GET("/api/catalog/nomenclatures", {
      params: { query: { limit: 100 } },
    });

    if (response.ok && data) {
      addOptions.value = data.items;
    }
  } finally {
    addLoading.value = false;
  }
}

async function submitComponent(): Promise<void> {
  const quantity = Number(addForm.quantity.replace(",", "."));

  if (!addForm.nomenclature_id || !Number.isFinite(quantity) || quantity <= 0) {
    ElMessage.warning("Выберите позицию и укажите количество больше нуля");
    return;
  }

  adding.value = true;

  try {
    const { response, error: failure } = await api.POST(
      "/api/production/orders/{order_id}/components",
      {
        params: { path: { order_id: orderId } },
        body: {
          nomenclature_id: addForm.nomenclature_id,
          quantity: String(quantity),
        },
      },
    );

    if (!response.ok) {
      showError(
        messageOf(failure, `Не удалось добавить вход: ${response.status}`),
      );
      return;
    }

    ElMessage.success("Вход добавлен");
    addOpen.value = false;
    await load();
  } finally {
    adding.value = false;
  }
}

async function persistActuals(): Promise<boolean> {
  error.value = "";
  const editableLines = [...components.value, ...outputs.value];
  const { response, error: failure } = await api.PATCH(
    "/api/production/orders/{order_id}",
    {
      params: { path: { order_id: orderId } },
      body: {
        actuals: editableLines.map((line) => ({
          line_id: line.id,
          quantity: String(actuals[line.id] ?? 0),
          lot_id: line.role === "component" ? selectedLots[line.id] ?? null : null,
          expires_at: line.role === "output" ? expiries[line.id] ?? null : null,
        })),
      },
    },
  );

  if (!response.ok) {
    showError(
      messageOf(failure, `Не удалось сохранить факт: ${response.status}`),
    );

    return false;
  }

  return true;
}

async function saveActuals(): Promise<void> {
  saving.value = true;

  try {
    if (await persistActuals()) {
      ElMessage.success("Факт сохранён");
      await load();
    }
  } finally {
    saving.value = false;
  }
}

async function saveVetis(): Promise<void> {
  error.value = "";
  savingVetis.value = true;

  try {
    const { response, error: failure } = await api.PATCH(
      "/api/production/orders/{order_id}/vetis",
      {
        params: { path: { order_id: orderId } },
        body: {
          status: vetis.status,
          operation_id: vetis.operation_id.trim() || null,
          no_vsd_reason: vetis.no_vsd_reason.trim() || null,
          outputs: outputs.value.map((line) => ({
            line_id: line.id,
            production_vsd_number:
              outputVetis[line.id]?.vsd_number.trim() || null,
            production_vsd_guid: outputVetis[line.id]?.vsd_guid.trim() || null,
            batch_id: outputVetis[line.id]?.batch_id.trim() || null,
          })),
        },
      },
    );

    if (!response.ok) {
      showError(
        messageOf(failure, `Не удалось сохранить ВетИС: ${response.status}`),
      );
      return;
    }

    await load();
  } finally {
    savingVetis.value = false;
  }
}

async function askPostOrder(): Promise<void> {
  if (!canFinish.value) {
    showError(finishHint.value);
    return;
  }

  const confirmed = await confirm({
    title:
      "Завершить производство? Сырьё будет списано, готовая продукция приходована.",
    confirmText: "Завершить производство",
  });

  if (confirmed) {
    await finishProduction();
  }
}

async function finishProduction(): Promise<void> {
  posting.value = true;

  try {
    if (!(await persistActuals())) {
      return;
    }

    const { response, error: failure } = await api.POST(
      "/api/production/orders/{order_id}/post",
      { params: { path: { order_id: orderId } } },
    );

    if (!response.ok) {
      showError(
        messageOf(
          failure,
          `Не удалось завершить производство: ${response.status}`,
        ),
      );
    } else {
      ElMessage.success("Производство проведено");
    }

    await load();
  } finally {
    posting.value = false;
  }
}

async function askUnpostOrder(): Promise<void> {
  const confirmed = await confirm({
    title:
      "Отменить проведение? Движения будут сторнированы, задание вернётся в черновик.",
    confirmText: "Отменить проведение",
    danger: true,
  });

  if (confirmed) {
    await unpostOrder();
  }
}

async function unpostOrder(): Promise<void> {
  error.value = "";
  unposting.value = true;

  try {
    const { response, error: failure } = await api.POST(
      "/api/production/orders/{order_id}/unpost",
      { params: { path: { order_id: orderId } } },
    );

    if (!response.ok) {
      showError(
        messageOf(
          failure,
          `Не удалось отменить проведение: ${response.status}`,
        ),
      );
      await load();
      return;
    }

    ElMessage.success("Проведение отменено");
    await load();
  } finally {
    unposting.value = false;
  }
}

async function cancelOrder(): Promise<void> {
  error.value = "";
  cancelling.value = true;

  try {
    const { response, error: failure } = await api.POST(
      "/api/production/orders/{order_id}/cancel",
      { params: { path: { order_id: orderId } } },
    );

    if (!response.ok) {
      showError(
        messageOf(failure, `Не удалось отменить: ${response.status}`),
      );
      return;
    }

    ElMessage.success("Задание отменено");
    await load();
  } finally {
    cancelling.value = false;
  }
}

onMounted(load);
</script>

<style scoped>
.back {
  display: inline-block;
  margin-bottom: 12px;
  color: #909399;
  text-decoration: none;
}

.group {
  margin: 24px 0 12px;
  font-size: 16px;
}

.group__action {
  margin-left: 12px;
  font-size: 13px;
}

.add-line {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  margin-bottom: 12px;
}

.add-line__name {
  width: 360px;
}

.add-line__qty {
  width: 160px;
}

.alert {
  margin-top: 20px;
}

.hint {
  margin-top: 20px;
  color: #e6a23c;
}

.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  align-items: center;
  margin-top: 24px;
}
</style>
