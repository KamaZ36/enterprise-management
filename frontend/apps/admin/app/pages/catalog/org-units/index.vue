<template>
  <div class="page">
    <h1 class="page__title">Организация</h1>
    <p class="page__subtitle">
      Структура компании в виде папок. Права и складские документы привязаны к подразделению.
    </p>

    <ViewOnlyNotice view="org_unit.read" edit="org_unit.update" />

    <el-alert
      v-if="notice"
      :title="notice"
      type="success"
      :closable="false"
      show-icon
      class="notice"
    />
    <el-alert
      v-if="error"
      :title="error"
      type="error"
      :closable="false"
      show-icon
      class="notice"
    />

    <div class="layout">
      <el-card class="panel" shadow="never">
        <div class="panel__head">
          <el-input
            v-model="filter"
            placeholder="Поиск подразделения"
            clearable
            size="small"
          />
        </div>

        <div class="panel__actions">
          <el-button
            v-if="can('org_unit.create')"
            type="primary"
            size="small"
            @click="openCreate"
          >
            Добавить
          </el-button>
          <el-button size="small" @click="toggleExpand">{{ expandAll ? "Свернуть" : "Развернуть" }}</el-button>
          <el-button size="small" :loading="pending" @click="load">Обновить</el-button>
        </div>

        <el-tree
          :key="treeKey"
          ref="treeRef"
          v-loading="pending"
          class="tree"
          :data="tree"
          node-key="id"
          :props="{ label: 'name', children: 'children' }"
          :default-expand-all="expandAll"
          :expand-on-click-node="false"
          highlight-current
          :filter-node-method="filterNode as never"
          @node-click="select"
        >
          <template #default="{ node, data }">
            <span class="node">
              <el-icon class="node__icon">
                <FolderOpened v-if="node.expanded && data.children.length" />
                <Folder v-else />
              </el-icon>
              <span class="node__name">{{ data.name }}</span>
              <span class="node__code mono">{{ data.code }}</span>
              <el-tag size="small" effect="plain">{{ typeLabel(data.type) }}</el-tag>
              <el-tag v-if="!data.is_active" size="small" type="info" effect="light">
                закрыто
              </el-tag>
            </span>
          </template>
        </el-tree>

        <el-empty v-if="!tree.length && !pending" description="Структура пуста" :image-size="80" />
      </el-card>

      <el-card class="panel" shadow="never">
        <template v-if="selected">
          <div class="panel__head">
            <div class="panel__title">{{ selected.name }}</div>
            <el-button v-if="can('org_unit.update')" text @click="openEdit">
              Изменить
            </el-button>
          </div>

          <el-descriptions :column="1" border>
            <el-descriptions-item label="Код">
              <span class="mono">{{ selected.code }}</span>
            </el-descriptions-item>
            <el-descriptions-item label="Тип">{{ typeLabel(selected.type) }}</el-descriptions-item>
            <el-descriptions-item label="Родитель">
              {{ parentName(selected.parent_id) }}
            </el-descriptions-item>
            <el-descriptions-item label="Адрес">{{ selected.address ?? "—" }}</el-descriptions-item>
            <el-descriptions-item label="Телефон">
              {{ selected.phone_number ?? "—" }}
            </el-descriptions-item>
            <el-descriptions-item label="На сайте">
              <el-tag :type="selected.is_public ? 'success' : 'info'" effect="light">
                {{ selected.is_public ? "показывается" : "скрыто" }}
              </el-tag>
              <span v-if="selected.is_public" class="hint-inline">
                {{ publicStatusLabel(selected.public_status) }}
              </span>
            </el-descriptions-item>
            <el-descriptions-item label="Часы работы">
              {{ formatHours(selected.working_hours ?? []) }}
            </el-descriptions-item>
            <el-descriptions-item label="Координаты">
              {{ formatCoordinates(selected.latitude, selected.longitude) }}
            </el-descriptions-item>
            <el-descriptions-item label="Группа точек">
              {{ selected.public_group ?? "—" }}
            </el-descriptions-item>
            <el-descriptions-item label="Дата открытия">
              {{ formatDate(selected.opening_date) }}
            </el-descriptions-item>
            <el-descriptions-item label="Порядок">
              {{ selected.sort_order }}
            </el-descriptions-item>
            <el-descriptions-item label="Статус">
              <el-tag :type="selected.is_active ? 'success' : 'info'" effect="light">
                {{ selected.is_active ? "активно" : "закрыто" }}
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="Вложено">
              {{ childrenOf(selected.id).length }}
            </el-descriptions-item>
          </el-descriptions>
        </template>

        <el-empty v-else description="Выберите подразделение в дереве" :image-size="80" />
      </el-card>
    </div>

    <el-dialog v-model="editOpen" title="Изменить подразделение" width="720" class="org-dialog">
      <el-form label-position="top" @submit.prevent>
        <el-form-item label="Название">
          <el-input v-model="editForm.name" />
        </el-form-item>

        <el-form-item label="Адрес">
          <el-input v-model="editForm.address" />
        </el-form-item>

        <el-form-item label="Телефон">
          <el-input v-model="editForm.phone_number" />
        </el-form-item>

        <el-divider content-position="left">На сайте</el-divider>

        <el-form-item label="Показывать на сайте">
          <el-switch v-model="editForm.is_public" />
          <span class="hint">На лендинг попадают только магазины и кафе с этим флагом</span>
        </el-form-item>

        <div class="form-grid">
          <el-form-item label="Статус на сайте">
            <el-select v-model="editForm.public_status" style="width: 100%">
              <el-option
                v-for="(title, code) in PUBLIC_STATUSES"
                :key="code"
                :label="title"
                :value="code"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="Дата открытия">
            <el-date-picker
              v-model="editForm.opening_date"
              type="date"
              value-format="YYYY-MM-DD"
              placeholder="Если известна"
              clearable
              style="width: 100%"
            />
          </el-form-item>
        </div>

        <el-form-item label="Часы работы">
          <div class="hours">
            <div
              v-for="(row, index) in editForm.working_hours"
              :key="index"
              class="hours__row"
            >
              <el-select
                v-model="row.days"
                multiple
                collapse-tags
                placeholder="Дни недели"
                style="width: 205px"
              >
                <el-option
                  v-for="day in WEEK_DAYS"
                  :key="day.value"
                  :label="day.label"
                  :value="day.value"
                />
              </el-select>
              <el-time-select
                v-model="row.opens"
                start="00:00"
                step="00:30"
                end="23:30"
                placeholder="Открытие"
                style="width: 125px"
              />
              <span class="hours__dash">—</span>
              <el-time-select
                v-model="row.closes"
                start="00:00"
                step="00:30"
                end="23:30"
                placeholder="Закрытие"
                style="width: 125px"
              />
              <el-button
                text
                type="danger"
                @click="removeHours(editForm.working_hours, index)"
              >
                Удалить
              </el-button>
            </div>
            <el-button size="small" @click="addHours(editForm.working_hours)">
              Добавить интервал
            </el-button>
          </div>
        </el-form-item>

        <div class="form-grid">
          <el-form-item label="Широта">
            <el-input v-model="editForm.latitude" placeholder="51.123456" />
          </el-form-item>
          <el-form-item label="Долгота">
            <el-input v-model="editForm.longitude" placeholder="40.123456" />
          </el-form-item>
        </div>

        <div class="form-grid">
          <el-form-item label="Группа точек">
            <el-input
              v-model="editForm.public_group"
              placeholder="gribanovsky"
            />
          </el-form-item>
          <el-form-item label="Порядок на сайте">
            <el-input-number v-model="editForm.sort_order" :min="0" />
          </el-form-item>
        </div>
        <p class="hint">
          Одинаковая группа объединяет магазин и кафе в одном здании в одну
          карточку. Адрес и координаты можно заполнить у любого подразделения
          группы.
        </p>

        <el-divider content-position="left">Учёт</el-divider>

        <el-form-item label="Статус">
          <el-switch v-model="editForm.is_active" />
          <span class="hint">закрытое подразделение остаётся в структуре, но не используется как складская локация</span>
        </el-form-item>

        <el-alert v-if="editError" :title="editError" type="error" :closable="false" show-icon />
      </el-form>

      <template #footer>
        <el-button @click="editOpen = false">Отмена</el-button>
        <el-button type="primary" :loading="saving" @click="saveEdit">Сохранить</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="createOpen" title="Новое подразделение" width="720" class="org-dialog">
      <el-form label-position="top" @submit.prevent>
        <el-form-item label="Родительская папка">
          <el-select v-model="form.parent_id" placeholder="Выберите родителя" style="width: 100%">
            <el-option
              v-for="unit in units"
              :key="unit.id"
              :label="unit.name"
              :value="unit.id"
            />
          </el-select>
        </el-form-item>

        <div class="form-grid">
          <el-form-item label="Тип">
            <el-select v-model="form.type" style="width: 100%">
              <el-option
                v-for="(title, code) in ORG_UNIT_TYPES"
                :key="code"
                :label="title"
                :value="code"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="Код">
            <el-input v-model="form.code" placeholder="SHOP-01" />
          </el-form-item>
          <el-form-item label="Название">
            <el-input v-model="form.name" placeholder="Магазин на Ленина" />
          </el-form-item>
          <el-form-item label="Телефон">
            <el-input v-model="form.phone_number" />
          </el-form-item>
        </div>

        <el-form-item label="Адрес">
          <el-input v-model="form.address" />
        </el-form-item>

        <el-divider content-position="left">На сайте</el-divider>

        <el-form-item label="Показывать на сайте">
          <el-switch v-model="form.is_public" />
          <span class="hint">На лендинг попадают только магазины и кафе с этим флагом</span>
        </el-form-item>

        <div class="form-grid">
          <el-form-item label="Статус на сайте">
            <el-select v-model="form.public_status" style="width: 100%">
              <el-option
                v-for="(title, code) in PUBLIC_STATUSES"
                :key="code"
                :label="title"
                :value="code"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="Дата открытия">
            <el-date-picker
              v-model="form.opening_date"
              type="date"
              value-format="YYYY-MM-DD"
              placeholder="Если известна"
              clearable
              style="width: 100%"
            />
          </el-form-item>
        </div>

        <el-form-item label="Часы работы">
          <div class="hours">
            <div
              v-for="(row, index) in form.working_hours"
              :key="index"
              class="hours__row"
            >
              <el-select
                v-model="row.days"
                multiple
                collapse-tags
                placeholder="Дни недели"
                style="width: 205px"
              >
                <el-option
                  v-for="day in WEEK_DAYS"
                  :key="day.value"
                  :label="day.label"
                  :value="day.value"
                />
              </el-select>
              <el-time-select
                v-model="row.opens"
                start="00:00"
                step="00:30"
                end="23:30"
                placeholder="Открытие"
                style="width: 125px"
              />
              <span class="hours__dash">—</span>
              <el-time-select
                v-model="row.closes"
                start="00:00"
                step="00:30"
                end="23:30"
                placeholder="Закрытие"
                style="width: 125px"
              />
              <el-button
                text
                type="danger"
                @click="removeHours(form.working_hours, index)"
              >
                Удалить
              </el-button>
            </div>
            <el-button size="small" @click="addHours(form.working_hours)">
              Добавить интервал
            </el-button>
          </div>
        </el-form-item>

        <div class="form-grid">
          <el-form-item label="Широта">
            <el-input v-model="form.latitude" placeholder="51.123456" />
          </el-form-item>
          <el-form-item label="Долгота">
            <el-input v-model="form.longitude" placeholder="40.123456" />
          </el-form-item>
        </div>

        <div class="form-grid">
          <el-form-item label="Группа точек">
            <el-input v-model="form.public_group" placeholder="gribanovsky" />
          </el-form-item>
          <el-form-item label="Порядок на сайте">
            <el-input-number v-model="form.sort_order" :min="0" />
          </el-form-item>
        </div>

        <el-alert v-if="createError" :title="createError" type="error" :closable="false" show-icon />
      </el-form>

      <template #footer>
        <el-button @click="createOpen = false">Отмена</el-button>
        <el-button
          type="primary"
          :loading="saving"
          :disabled="!form.parent_id || !form.code || !form.name"
          @click="createUnit"
        >
          Создать
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { CAN } from "~/utils/access";

import { Folder, FolderOpened } from "@element-plus/icons-vue";
import type { components } from "@md/api-client";

definePageMeta({ permissions: CAN.orgUnitsOpen });

type OrgUnit = components["schemas"]["OrgUnitSchema"];
type OrgUnitNode = OrgUnit & { children: OrgUnitNode[] };
type PublicStatus = "open" | "coming_soon";
type WorkingHourDraft = { days: number[]; opens: string; closes: string };
type PublicFormFields = {
  working_hours: WorkingHourDraft[];
  latitude: string;
  longitude: string;
  is_public: boolean;
  public_status: PublicStatus;
  opening_date: string;
  public_group: string;
  sort_order: number;
};

const ORG_UNIT_TYPES: Record<string, string> = {
  root: "Компания",
  production: "Производство",
  group: "Группа",
  cafe: "Кафе",
  shop: "Магазин",
};

const PUBLIC_STATUSES: Record<string, string> = {
  open: "Открыто",
  coming_soon: "Скоро открытие",
};

const WEEK_DAYS = [
  { value: 1, label: "Пн" },
  { value: 2, label: "Вт" },
  { value: 3, label: "Ср" },
  { value: 4, label: "Чт" },
  { value: 5, label: "Пт" },
  { value: 6, label: "Сб" },
  { value: 7, label: "Вс" },
];

const DAY_LABELS = ["", "Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"];

const api = useApi();
const { can } = useCurrentUser();

const units = ref<OrgUnit[]>([]);
const selected = ref<OrgUnit | null>(null);
const pending = ref(false);
const error = ref("");
const notice = ref("");

const filter = ref("");
const expandAll = ref(true);
const treeKey = ref(0);
const treeRef = ref();

const createOpen = ref(false);
const editOpen = ref(false);
const editError = ref("");
const editForm = reactive({
  name: "",
  address: "",
  phone_number: "",
  is_active: true,
  working_hours: [] as WorkingHourDraft[],
  latitude: "",
  longitude: "",
  is_public: false,
  public_status: "open" as PublicStatus,
  opening_date: "",
  public_group: "",
  sort_order: 0,
});
const saving = ref(false);
const createError = ref("");

const form = reactive({
  parent_id: "",
  type: "group",
  code: "",
  name: "",
  address: "",
  phone_number: "",
  working_hours: [] as WorkingHourDraft[],
  latitude: "",
  longitude: "",
  is_public: false,
  public_status: "open" as PublicStatus,
  opening_date: "",
  public_group: "",
  sort_order: 0,
});

const tree = computed<OrgUnitNode[]>(() => {
  const nodes = new Map<string, OrgUnitNode>();
  for (const unit of units.value) {
    nodes.set(unit.id, { ...unit, children: [] });
  }

  const roots: OrgUnitNode[] = [];
  for (const node of nodes.values()) {
    const parent = node.parent_id ? nodes.get(node.parent_id) : undefined;
    if (parent) {
      parent.children.push(node);
    } else {
      roots.push(node);
    }
  }

  return roots;
});

function typeLabel(code: string): string {
  return ORG_UNIT_TYPES[code] ?? code;
}

function publicStatusLabel(code: string): string {
  return PUBLIC_STATUSES[code] ?? code;
}

function parentName(parentId: string | null): string {
  if (!parentId) {
    return "—";
  }

  return units.value.find((unit) => unit.id === parentId)?.name ?? "—";
}

function childrenOf(unitId: string): OrgUnit[] {
  return units.value.filter((unit) => unit.parent_id === unitId);
}

function filterNode(value: string, data: OrgUnitNode): boolean {
  if (!value) {
    return true;
  }

  const needle = value.toLowerCase();

  return (
    data.name.toLowerCase().includes(needle) ||
    data.code.toLowerCase().includes(needle)
  );
}

function toggleExpand(): void {
  expandAll.value = !expandAll.value;
  treeKey.value += 1;
}

function select(data: OrgUnit): void {
  selected.value = data;
}

function addHours(list: WorkingHourDraft[]): void {
  list.push({ days: [1, 2, 3, 4, 5], opens: "09:00", closes: "18:00" });
}

function removeHours(list: WorkingHourDraft[], index: number): void {
  list.splice(index, 1);
}

function formatDays(days: number[]): string {
  const sorted = [...new Set(days)]
    .filter((day) => day >= 1 && day <= 7)
    .sort((a, b) => a - b);

  if (!sorted.length) {
    return "";
  }
  if (sorted.length === 7) {
    return "Ежедневно";
  }

  const parts: string[] = [];
  let start = sorted[0]!;
  let previous = start;

  for (let index = 1; index < sorted.length; index += 1) {
    const day = sorted[index]!;
    if (day === previous + 1) {
      previous = day;
      continue;
    }

    parts.push(
      start === previous
        ? DAY_LABELS[start]!
        : `${DAY_LABELS[start]}–${DAY_LABELS[previous]}`,
    );
    start = day;
    previous = day;
  }

  parts.push(
    start === previous
      ? DAY_LABELS[start]!
      : `${DAY_LABELS[start]}–${DAY_LABELS[previous]}`,
  );

  return parts.join(", ");
}

function formatHours(hours: WorkingHourDraft[]): string {
  if (!hours.length) {
    return "—";
  }

  return hours
    .map((interval) => {
      const days = formatDays(interval.days);
      return `${days} ${interval.opens}–${interval.closes}`;
    })
    .join("; ");
}

function formatDate(value: string | null | undefined): string {
  if (!value) {
    return "—";
  }

  const date = new Date(`${value}T00:00:00`);

  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleDateString("ru-RU");
}

function formatCoordinates(
  latitude: number | null | undefined,
  longitude: number | null | undefined,
): string {
  if (latitude == null || longitude == null) {
    return "—";
  }

  return `${latitude}, ${longitude}`;
}

function parseCoordinate(
  value: string,
  label: string,
  min: number,
  max: number,
): number | null {
  const raw = value.trim().replace(",", ".");

  if (!raw) {
    return null;
  }

  const parsed = Number(raw);

  if (!Number.isFinite(parsed) || parsed < min || parsed > max) {
    throw new Error(`${label}: укажите число от ${min} до ${max}`);
  }

  return parsed;
}

function normalizeHours(rows: WorkingHourDraft[]): WorkingHourDraft[] {
  return rows.map((row) => {
    if (!row.days.length || !row.opens || !row.closes) {
      throw new Error("Заполните дни и время в расписании");
    }

    return {
      days: [...row.days].sort((a, b) => a - b),
      opens: row.opens,
      closes: row.closes,
    };
  });
}

function buildPublicFields(values: PublicFormFields) {
  return {
    working_hours: normalizeHours(values.working_hours),
    latitude: parseCoordinate(values.latitude, "Широта", -90, 90),
    longitude: parseCoordinate(values.longitude, "Долгота", -180, 180),
    is_public: values.is_public,
    public_status: values.public_status,
    opening_date: values.opening_date || null,
    public_group: values.public_group.trim() || null,
    sort_order: values.sort_order,
  };
}

function resetPublicFields(target: PublicFormFields): void {
  target.working_hours = [];
  target.latitude = "";
  target.longitude = "";
  target.is_public = false;
  target.public_status = "open";
  target.opening_date = "";
  target.public_group = "";
  target.sort_order = 0;
}

function reasonOf(status: number, fallback: string): string {
  if (status === 403) {
    return "Нет прав на это действие";
  }
  if (status === 409) {
    return "Подразделение с таким кодом уже есть";
  }
  if (status === 422) {
    return "Проверьте заполненные поля";
  }

  return `${fallback}: ${status}`;
}

async function load(): Promise<void> {
  pending.value = true;
  error.value = "";

  try {
    const { data, response } = await api.GET("/api/business/org-units", {});
    if (!response.ok || !data) {
      throw new Error(reasonOf(response.status, "Не удалось загрузить структуру"));
    }

    units.value = data;

    if (selected.value) {
      selected.value = data.find((unit) => unit.id === selected.value?.id) ?? null;
    }
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : "Ошибка загрузки";
    units.value = [];
  } finally {
    pending.value = false;
  }
}

function openCreate(): void {
  createError.value = "";
  notice.value = "";
  form.parent_id = selected.value?.id ?? tree.value[0]?.id ?? "";
  form.type = "group";
  form.code = "";
  form.name = "";
  form.address = "";
  form.phone_number = "";
  resetPublicFields(form);
  createOpen.value = true;
}

async function createUnit(): Promise<void> {
  saving.value = true;
  createError.value = "";

  try {
    const publicFields = buildPublicFields(form);
    const { response } = await api.POST("/api/business/org-units", {
      body: {
        parent_id: form.parent_id,
        type: form.type as OrgUnit["type"],
        code: form.code.trim(),
        name: form.name.trim(),
        address: form.address.trim() || null,
        phone_number: form.phone_number.trim() || null,
        ...publicFields,
      } as never,
    });

    if (!response.ok) {
      throw new Error(reasonOf(response.status, "Не удалось создать подразделение"));
    }

    createOpen.value = false;
    notice.value = `Подразделение «${form.name.trim()}» создано`;
    await load();
    treeRef.value?.setCurrentKey(form.parent_id);
  } catch (cause) {
    createError.value = cause instanceof Error ? cause.message : "Ошибка создания";
  } finally {
    saving.value = false;
  }
}

watch(filter, (value) => {
  treeRef.value?.filter(value);
});

function openEdit(): void {
  const current = selected.value;
  if (!current) {
    return;
  }

  editError.value = "";
  notice.value = "";
  editForm.name = current.name;
  editForm.address = current.address ?? "";
  editForm.phone_number = current.phone_number ?? "";
  editForm.is_active = current.is_active;
  editForm.working_hours = (current.working_hours ?? []).map((interval) => ({
    days: [...interval.days],
    opens: interval.opens,
    closes: interval.closes,
  }));
  editForm.latitude = current.latitude != null ? String(current.latitude) : "";
  editForm.longitude =
    current.longitude != null ? String(current.longitude) : "";
  editForm.is_public = current.is_public;
  editForm.public_status = current.public_status as PublicStatus;
  editForm.opening_date = current.opening_date ?? "";
  editForm.public_group = current.public_group ?? "";
  editForm.sort_order = current.sort_order ?? 0;
  editOpen.value = true;
}

async function saveEdit(): Promise<void> {
  const current = selected.value;
  if (!current) {
    return;
  }

  saving.value = true;
  editError.value = "";

  try {
    const body: Record<string, unknown> = {};
    if (editForm.name.trim() !== current.name) {
      body.name = editForm.name.trim();
    }
    if (editForm.address.trim() !== (current.address ?? "")) {
      body.address = editForm.address.trim() || null;
    }
    if (editForm.phone_number.trim() !== (current.phone_number ?? "")) {
      body.phone_number = editForm.phone_number.trim() || null;
    }
    if (editForm.is_active !== current.is_active) {
      body.is_active = editForm.is_active;
    }

    const publicFields = buildPublicFields(editForm);
    if (
      JSON.stringify(publicFields.working_hours) !==
      JSON.stringify(current.working_hours ?? [])
    ) {
      body.working_hours = publicFields.working_hours;
    }
    if (publicFields.latitude !== (current.latitude ?? null)) {
      body.latitude = publicFields.latitude;
    }
    if (publicFields.longitude !== (current.longitude ?? null)) {
      body.longitude = publicFields.longitude;
    }
    if (publicFields.is_public !== current.is_public) {
      body.is_public = publicFields.is_public;
    }
    if (publicFields.public_status !== current.public_status) {
      body.public_status = publicFields.public_status;
    }
    if (publicFields.opening_date !== (current.opening_date ?? null)) {
      body.opening_date = publicFields.opening_date;
    }
    if (publicFields.public_group !== (current.public_group ?? null)) {
      body.public_group = publicFields.public_group;
    }
    if (publicFields.sort_order !== current.sort_order) {
      body.sort_order = publicFields.sort_order;
    }

    if (!Object.keys(body).length) {
      editOpen.value = false;
      return;
    }

    const { response, error: failure } = await api.PATCH(
      "/api/business/org-units/{org_unit_id}",
      {
        params: { path: { org_unit_id: current.id } },
        body: body as never,
      },
    );

    if (!response.ok) {
      const payload = failure as { message?: string } | undefined;
      throw new Error(
        payload?.message ?? `Не удалось сохранить: ${response.status}`,
      );
    }

    editOpen.value = false;
    notice.value = "Изменения сохранены";
    await load();
  } catch (cause) {
    editError.value = cause instanceof Error ? cause.message : "Ошибка сохранения";
  } finally {
    saving.value = false;
  }
}

onMounted(async () => {
  await load();
});
</script>

<style scoped>
.notice {
  margin-bottom: 16px;
}

.layout {
  display: grid;
  grid-template-columns: minmax(420px, 1fr) minmax(320px, 420px);
  gap: 16px;
  align-items: start;
}

.panel {
  border-radius: 10px;
}

.panel__head {
  margin-bottom: 10px;
}

.panel__actions {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
}

.panel__title {
  font-size: 16px;
  font-weight: 600;
  margin-bottom: 12px;
}

.tree {
  background: transparent;
}

.node {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding-right: 8px;
}

.node__icon {
  color: #b8860b;
}

.node__name {
  font-weight: 500;
}

.node__code {
  color: #909399;
}

.form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0 16px;
}

.hint {
  display: block;
  margin: 4px 0 0;
  color: #909399;
  font-size: 12px;
  line-height: 1.45;
}

.hint-inline {
  margin-left: 8px;
  color: #909399;
  font-size: 12px;
}

.hours {
  display: grid;
  gap: 8px;
  width: 100%;
}

.hours__row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.hours__dash {
  color: #909399;
}

:deep(.org-dialog .el-dialog__body) {
  max-height: 70vh;
  overflow-y: auto;
}
</style>
