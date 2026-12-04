<template>
  <div class="page">
    <h1 class="page__title">Номенклатура</h1>
    <p class="page__subtitle">Найдено: {{ total }}</p>

    <ViewOnlyNotice view="nomenclature.read" edit="nomenclature.update" />
    <div class="page__toolbar">
      <el-button v-if="canAll(CAN.nomenclatureCreate)" type="primary" @click="openCreate">
        Создать номенклатуру
      </el-button>
      <el-input
        v-model="search"
        placeholder="Название, артикул или штрихкод"
        clearable
        style="max-width: 320px"
        @keyup.enter="applySearch"
        @clear="applySearch"
      />
      <el-button @click="applySearch">Найти</el-button>
      <el-button :loading="pending" @click="load">Обновить</el-button>
    </div>

    <el-alert
      v-if="notice"
      :title="notice"
      type="success"
      :closable="false"
      show-icon
      class="page__error"
    />
    <el-alert
      v-if="error"
      :title="error"
      type="error"
      :closable="false"
      show-icon
      class="page__error"
    />

    <el-table v-loading="pending" :data="items" stripe border>
      <el-table-column prop="sku" label="Артикул" width="180" />
      <el-table-column label="Штрихкод" width="160">
        <template #default="{ row }">{{ row.gtin ?? "—" }}</template>
      </el-table-column>
      <el-table-column prop="name" label="Название" min-width="260" />
      <el-table-column label="Ед." width="90">
        <template #default="{ row }">{{ label(UNITS, row.unit) }}</template>
      </el-table-column>
      <el-table-column label="Статус" width="120">
        <template #default="{ row }">
          <el-tag :type="row.is_active ? 'success' : 'info'" effect="light">
            {{ row.is_active ? "в работе" : "закрыта" }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="Склад" width="130">
        <template #default="{ row }">
          <el-tag v-if="row.is_stock_tracked" type="success" effect="light">
            склад
          </el-tag>
          <el-tag v-else type="info" effect="light">без склада</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="category_name" label="Категория" min-width="200" />
      <el-table-column label="ВетИС" width="130">
        <template #default="{ row }">
          <el-tag
            v-if="row.requires_vetis"
            type="warning"
            effect="light"
          >
            нужен
          </el-tag>
          <el-tag v-else type="info" effect="light">не нужен</el-tag>
        </template>
      </el-table-column>

      <el-table-column v-if="can('price.read')" width="120" align="right">

        <template #default="{ row }">

          <el-button text type="primary" @click="openPrices(row as { id: string; name: string })">Цены</el-button>

        </template>

      </el-table-column>


      <el-table-column v-if="can('nomenclature.update')" width="130" align="right">
        <template #default="{ row }">
          <el-button text @click="openEdit(row as Nomenclature)">Изменить</el-button>
        </template>
      </el-table-column>

      <template #empty>
        <el-empty :description="search ? 'Ничего не найдено' : 'Номенклатуры пока нет'" />
      </template>
    </el-table>

    <el-pagination
      v-model:current-page="page"
      class="pager"
      layout="prev, pager, next, total"
      :page-size="PAGE_SIZE"
      :total="total"
      :disabled="pending"
    />

    <el-dialog v-model="pricesOpen" :title="pricesTitle" width="680">
      <el-alert
        v-if="pricesError"
        :title="pricesError"
        type="error"
        :closable="false"
        show-icon
        class="page__error"
      />

      <el-empty
        v-if="!pricesPending && !prices.length"
        description="Прайс-листов пока нет — заводить цены пока не в чем"
      />

      <el-table v-else v-loading="pricesPending" :data="prices" stripe border>
        <el-table-column prop="price_list_name" label="Прайс-лист" min-width="240" />
        <el-table-column label="Цена, ₽" width="180">
          <template #default="{ row }">
            <el-input
              v-model="priceInputs[row.price_list_id]"
              size="small"
              placeholder="не задана"
            />
          </template>
        </el-table-column>
        <el-table-column label="Сейчас" width="140" align="right">
          <template #default="{ row }">
            <span v-if="row.value === null" style="color: #909399">не задана</span>
            <span v-else>{{ formatKopecks(row.value) }}</span>
          </template>
        </el-table-column>
        <el-table-column width="130" align="right">
          <template #default="{ row }">
            <el-button
              size="small"
              :loading="priceSaving === row.price_list_id"
              @click="savePrice(row as { price_list_id: string; value: number | null })"
            >
              Сохранить
            </el-button>
          </template>
        </el-table-column>
        <el-table-column label="Прайс-лист" width="130">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'info'" effect="light">
              {{ row.is_active ? "активен" : "выключен" }}
            </el-tag>
          </template>
        </el-table-column>
      </el-table>
    </el-dialog>

    <el-dialog v-model="createOpen" title="Новая номенклатура" width="640">
      <el-form label-position="top" @submit.prevent>
        <div class="form-grid">
          <el-form-item label="Артикул">
            <el-input v-model="form.sku" placeholder="BEEF-SHOULDER" />
            <span class="hint">можно не заполнять — сгенерируем автоматически</span>
          </el-form-item>
          <el-form-item label="Штрихкод (GTIN)">
            <el-input v-model="form.gtin" placeholder="4600000000017" maxlength="14" />
            <span class="hint">8, 13 или 14 цифр с упаковки</span>
          </el-form-item>
          <el-form-item label="Название">
            <el-input v-model="form.name" placeholder="Говядина лопатка" />
          </el-form-item>
          <el-form-item label="Единица измерения">
            <el-select v-model="form.unit" style="width: 100%">
              <el-option
                v-for="(title, code) in UNITS"
                :key="code"
                :label="title"
                :value="code"
              />
            </el-select>
          </el-form-item>
        </div>

        <el-form-item label="Категория">
          <el-select v-model="form.category_id" placeholder="Выберите категорию" style="width: 100%">
            <el-option
              v-for="category in categories"
              :key="category.id"
              :label="category.name"
              :value="category.id"
            />
          </el-select>
        </el-form-item>

        <el-form-item label="ВетИС">
          <el-select v-model="form.requires_vetis" style="width: 100%">
            <el-option label="Не требуется" :value="false" />
            <el-option label="Требуется ВСД" :value="true" />
          </el-select>
          <span class="hint">по умолчанию «не требуется»; включайте для мяса, молочки, рыбы</span>
        </el-form-item>

        <el-form-item label="Складской учёт">
          <el-switch v-model="form.is_stock_tracked" />
          <span class="hint">
            выключите для воды, льда и других расходников, которые не лежат на складе
          </span>
        </el-form-item>

        <el-form-item
          v-if="!form.is_stock_tracked"
          label="Цена для себестоимости, ₽ за ед."
        >
          <el-input v-model="form.cost_price" placeholder="15" />
          <span class="hint">по этой цене материал попадёт в себестоимость</span>
        </el-form-item>

        <el-form-item label="Фото для меню">
          <div class="photo">
            <div class="photo__preview">
              <img v-if="form.image_url" :src="form.image_url" alt="" />
              <span v-else class="photo__empty">нет фото</span>
            </div>

            <div class="photo__controls">
              <el-upload
                :show-file-list="false"
                accept="image/*"
                :http-request="uploadToCreate"
              >
                <el-button :loading="uploading">
                  {{ form.image_url ? "Заменить" : "Загрузить фото" }}
                </el-button>
              </el-upload>
              <el-button v-if="form.image_url" text @click="form.image_url = ''">
                Убрать
              </el-button>
              <span class="hint">JPG, PNG или WebP — сожмём и пересохраним сами</span>
            </div>
          </div>
        </el-form-item>

        <el-form-item label="Описание для меню">
          <el-input
            v-model="form.description"
            type="textarea"
            :rows="2"
            placeholder="Состав или короткое описание блюда"
          />
        </el-form-item>

        <el-alert
          v-if="createError"
          :title="createError"
          type="error"
          :closable="false"
          show-icon
        />
      </el-form>

      <template #footer>
        <el-button @click="createOpen = false">Отмена</el-button>
        <el-button
          type="primary"
          :loading="saving"
          :disabled="!form.name || !form.category_id"
          @click="createNomenclature"
        >
          Создать
        </el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="editOpen" title="Изменить номенклатуру" width="640">
      <el-form label-position="top" @submit.prevent>
        <el-form-item label="Название">
          <el-input v-model="editForm.name" />
        </el-form-item>

        <div class="form-grid">
          <el-form-item label="Единица измерения">
            <el-select v-model="editForm.unit" style="width: 100%">
              <el-option
                v-for="(title, code) in UNITS"
                :key="code"
                :label="title"
                :value="code"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="Штрихкод (GTIN)">
            <el-input v-model="editForm.gtin" placeholder="4600000000017" maxlength="14" />
            <span class="hint">8, 13 или 14 цифр; пусто — без штрихкода</span>
          </el-form-item>
        </div>

        <el-form-item label="Категория">
          <el-select v-model="editForm.category_id" style="width: 100%">
            <el-option
              v-for="category in categories"
              :key="category.id"
              :label="category.name"
              :value="category.id"
            />
          </el-select>
        </el-form-item>

        <el-form-item label="В работе">
          <el-switch v-model="editForm.is_active" />
          <span class="hint">закрытая позиция остаётся в документах, но её нельзя выбрать в новых</span>
        </el-form-item>

        <el-form-item label="ВетИС">
          <el-select v-model="editForm.requires_vetis" style="width: 100%">
            <el-option label="Не требуется" :value="false" />
            <el-option label="Требуется ВСД" :value="true" />
          </el-select>
        </el-form-item>

        <el-form-item label="Складской учёт">
          <el-switch v-model="editForm.is_stock_tracked" />
          <span class="hint">
            выключите для воды, льда и других расходников, которые не лежат на складе
          </span>
        </el-form-item>

        <el-form-item
          v-if="!editForm.is_stock_tracked"
          label="Цена для себестоимости, ₽ за ед."
        >
          <el-input v-model="editForm.cost_price" placeholder="15" />
          <span class="hint">по этой цене материал попадёт в себестоимость</span>
        </el-form-item>

        <el-form-item label="Фото для меню">
          <div class="photo">
            <div class="photo__preview">
              <img v-if="editForm.image_url" :src="editForm.image_url" alt="" />
              <span v-else class="photo__empty">нет фото</span>
            </div>

            <div class="photo__controls">
              <el-upload
                :show-file-list="false"
                accept="image/*"
                :http-request="uploadToEdit"
              >
                <el-button :loading="uploading">
                  {{ editForm.image_url ? "Заменить" : "Загрузить фото" }}
                </el-button>
              </el-upload>
              <el-button v-if="editForm.image_url" text @click="editForm.image_url = ''">
                Убрать
              </el-button>
              <span class="hint">JPG, PNG или WebP — сожмём и пересохраним сами</span>
            </div>
          </div>
        </el-form-item>

        <el-form-item label="Описание для меню">
          <el-input
            v-model="editForm.description"
            type="textarea"
            :rows="2"
            placeholder="Состав или короткое описание блюда"
          />
        </el-form-item>

        <el-alert
          v-if="editError"
          :title="editError"
          type="error"
          :closable="false"
          show-icon
        />
      </el-form>

      <template #footer>
        <el-button @click="editOpen = false">Отмена</el-button>
        <el-button type="primary" :loading="saving" @click="saveEdit">
          Сохранить
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">

import { CAN } from "~/utils/access";

definePageMeta({ permissions: CAN.nomenclaturesOpen });
import type { components } from "@md/api-client";

type Nomenclature = components["schemas"]["NomenclatureSchema"];
type Category = components["schemas"]["CategorySchema"];

const PAGE_SIZE = 20;

import { formatKopecks } from "@md/money";

const api = useApi();
const { can } = useCurrentUser();

const items = ref<Nomenclature[]>([]);
const categories = ref<Category[]>([]);
const total = ref(0);
const page = ref(1);
const search = ref("");
const applied = ref("");
const pending = ref(false);
const error = ref("");
const notice = ref("");

const createOpen = ref(false);
const editOpen = ref(false);
const editError = ref("");
const editRow = ref<Nomenclature | null>(null);
const editForm = reactive({
  name: "",
  category_id: "",
  unit: "kg" as Nomenclature["unit"],
  is_active: true,
  requires_vetis: false,
  is_stock_tracked: true,
  cost_price: "",
  image_url: "",
  description: "",
  gtin: "",
});
const saving = ref(false);
const uploading = ref(false);
const createError = ref("");

const form = reactive({
  sku: "",
  name: "",
  unit: "kg",
  category_id: "",
  requires_vetis: false,
  is_stock_tracked: true,
  cost_price: "",
  image_url: "",
  description: "",
  gtin: "",
});

function reasonOf(status: number, fallback: string): string {
  if (status === 403) {
    return "Нет прав на это действие";
  }
  if (status === 409) {
    return "Артикул или штрихкод уже заняты другой номенклатурой";
  }
  if (status === 422) {
    return "Проверьте заполненные поля";
  }

  return `${fallback}: ${status}`;
}

async function loadCategories(): Promise<void> {
  if (!can("category.read")) {
    return;
  }

  const { data, response } = await api.GET("/api/catalog/categories", {});
  if (response.ok && data) {
    categories.value = data;
  }
}

async function load(): Promise<void> {
  pending.value = true;
  error.value = "";

  try {
    const { data, response } = await api.GET("/api/catalog/nomenclatures", {
      params: {
        query: {
          search: applied.value || undefined,
          limit: PAGE_SIZE,
          offset: (page.value - 1) * PAGE_SIZE,
        },
      },
    });

    if (!response.ok || !data) {
      throw new Error(reasonOf(response.status, "Не удалось загрузить"));
    }

    items.value = data.items;
    total.value = data.total;
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : "Ошибка загрузки";
    items.value = [];
    total.value = 0;
  } finally {
    pending.value = false;
  }
}

function applySearch(): void {
  applied.value = search.value.trim();
  page.value = 1;
  load();
}

function openCreate(): void {
  createError.value = "";
  notice.value = "";
  form.sku = "";
  form.name = "";
  form.unit = "kg";
  form.category_id = categories.value[0]?.id ?? "";
  form.requires_vetis = false;
  form.is_stock_tracked = true;
  form.cost_price = "";
  form.image_url = "";
  form.description = "";
  form.gtin = "";
  createOpen.value = true;
}

function priceKopecks(raw: string): number | null | undefined {
  const cleaned = raw.trim().replace(",", ".");
  if (cleaned === "") {
    return null;
  }

  const value = Number(cleaned);
  if (!Number.isFinite(value) || value < 0) {
    return undefined;
  }

  return Math.round(value * 100);
}

async function createNomenclature(): Promise<void> {
  const costPrice = priceKopecks(form.cost_price);
  if (form.is_stock_tracked === false && costPrice === undefined) {
    createError.value = "Цена для себестоимости должна быть числом";
    return;
  }
  if (form.is_stock_tracked === false && costPrice === null) {
    createError.value = "Для позиции без склада укажите цену";
    return;
  }

  saving.value = true;
  createError.value = "";

  try {
    const { response } = await api.POST("/api/catalog/nomenclatures", {
      body: {
        sku: form.sku.trim() || null,
        name: form.name.trim(),
        unit: form.unit as Nomenclature["unit"],
        category_id: form.category_id,
        requires_vetis: form.requires_vetis,
        is_stock_tracked: form.is_stock_tracked,
        cost_price: form.is_stock_tracked ? null : costPrice,
        image_url: form.image_url.trim() || null,
        description: form.description.trim() || null,
        gtin: form.gtin.trim() || null,
      },
    });

    if (!response.ok) {
      throw new Error(reasonOf(response.status, "Не удалось создать номенклатуру"));
    }

    createOpen.value = false;
    notice.value = `Номенклатура «${form.name.trim()}» создана`;
    await load();
  } catch (cause) {
    createError.value = cause instanceof Error ? cause.message : "Ошибка создания";
  } finally {
    saving.value = false;
  }
}


async function uploadPhoto(
  file: File,
  target: "create" | "edit",
): Promise<void> {
  const model = target === "create" ? form : editForm;
  const failure = target === "create" ? createError : editError;
  const payload = new FormData();
  payload.append("file", file);

  uploading.value = true;
  failure.value = "";
  notice.value = "";

  try {
    const { data, response, error } = await api.POST("/api/catalog/images", {
      body: payload as never,
    });

    if (!response.ok || !data) {
      const reason = error as { message?: string } | undefined;
      throw new Error(
        reason?.message ?? `Не удалось загрузить фото: ${response.status}`,
      );
    }

    model.image_url = data.url;
    notice.value = `Фото загружено: ${data.width}×${data.height}, ${Math.round(data.size_bytes / 1024)} КБ`;
  } catch (cause) {
    failure.value = cause instanceof Error ? cause.message : "Ошибка загрузки";
  } finally {
    uploading.value = false;
  }
}

function uploadToCreate(options: { file: File }): Promise<void> {
  return uploadPhoto(options.file, "create");
}

function uploadToEdit(options: { file: File }): Promise<void> {
  return uploadPhoto(options.file, "edit");
}

function openEdit(row: Nomenclature): void {
  editRow.value = row;
  editError.value = "";
  notice.value = "";
  editForm.name = row.name;
  editForm.category_id = row.category_id;
  editForm.unit = row.unit;
  editForm.is_active = row.is_active;
  editForm.requires_vetis = row.requires_vetis;
  editForm.is_stock_tracked = row.is_stock_tracked;
  editForm.cost_price =
    row.cost_price === null || row.cost_price === undefined
      ? ""
      : String(row.cost_price / 100);
  editForm.image_url = row.image_url ?? "";
  editForm.description = row.description ?? "";
  editForm.gtin = row.gtin ?? "";
  editOpen.value = true;
}


async function saveEdit(): Promise<void> {
  const row = editRow.value;
  if (!row) {
    return;
  }

  const body: Record<string, unknown> = {};
  if (editForm.name.trim() !== row.name) {
    body.name = editForm.name.trim();
  }
  if (editForm.category_id !== row.category_id) {
    body.category_id = editForm.category_id;
  }
  if (editForm.unit !== row.unit) {
    body.unit = editForm.unit;
  }
  if (editForm.is_active !== row.is_active) {
    body.is_active = editForm.is_active;
  }
  if (editForm.requires_vetis !== row.requires_vetis) {
    body.requires_vetis = editForm.requires_vetis;
  }
  if (editForm.is_stock_tracked !== row.is_stock_tracked) {
    body.is_stock_tracked = editForm.is_stock_tracked;
  }

  const costPrice = priceKopecks(editForm.cost_price);
  if (costPrice === undefined) {
    editError.value = "Цена для себестоимости должна быть числом";
    return;
  }
  const currentCostPrice = row.cost_price ?? null;
  if (costPrice !== currentCostPrice) {
    if (!editForm.is_stock_tracked && costPrice === null) {
      editError.value = "Для позиции без склада укажите цену";
      return;
    }
    body.cost_price = costPrice === null ? null : costPrice / 100;
  }

  if (editForm.image_url.trim() !== (row.image_url ?? "")) {
    body.image_url = editForm.image_url.trim();
  }
  if (editForm.description.trim() !== (row.description ?? "")) {
    body.description = editForm.description.trim();
  }
  if (editForm.gtin.trim() !== (row.gtin ?? "")) {
    body.gtin = editForm.gtin.trim();
  }

  if (!Object.keys(body).length) {
    editOpen.value = false;
    return;
  }

  saving.value = true;
  editError.value = "";

  try {
    const { response, error } = await api.PATCH(
      "/api/catalog/nomenclatures/{nomenclature_id}",
      {
        params: { path: { nomenclature_id: row.id } },
        body: body as never,
      },
    );

    if (!response.ok) {
      const payload = error as { message?: string } | undefined;
      throw new Error(payload?.message ?? `Не удалось сохранить: ${response.status}`);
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
  await loadCategories();
  await load();
});
watch(page, load);
type NomenclaturePrice = components["schemas"]["NomenclaturePriceSchema"];

const pricesOpen = ref(false);
const pricesPending = ref(false);
const pricesError = ref("");
const prices = ref<NomenclaturePrice[]>([]);
const pricesTitle = ref("Цены");
const pricesTarget = ref<{ id: string; name: string } | null>(null);

async function openPrices(row: { id: string; name: string }): Promise<void> {
  pricesError.value = "";
  prices.value = [];
  pricesTarget.value = { id: row.id, name: row.name };
  pricesTitle.value = `Цены: ${row.name}`;
  pricesOpen.value = true;
  pricesPending.value = true;

  try {
    const { data, response } = await api.GET(
      "/api/catalog/nomenclatures/{nomenclature_id}/prices",
      { params: { path: { nomenclature_id: row.id } } },
    );

    if (!response.ok || !data) {
      pricesError.value = "Не удалось загрузить цены";
      return;
    }

    prices.value = data.items;

    for (const item of data.items) {
      priceInputs[item.price_list_id] =
        item.value === null ? "" : toRubles(item.value);
    }
  } finally {
    pricesPending.value = false;
  }
}

const priceInputs = reactive<Record<string, string>>({});
const priceSaving = ref<string | null>(null);

function toRubles(value: number): string {
  return String(value / 100);
}

async function savePrice(row: {
  price_list_id: string;
  value: number | null;
}): Promise<void> {
  const target = pricesTarget.value;

  if (!target) {
    return;
  }

  const raw = (priceInputs[row.price_list_id] ?? "").replace(",", ".").trim();
  const price = Number(raw);

  if (!raw || Number.isNaN(price) || price < 0) {
    pricesError.value = "Введите цену числом, например 450 или 450,50";
    return;
  }

  priceSaving.value = row.price_list_id;

  try {
    const { response } = await api.POST("/api/catalog/price-lists/{price_list_id}/prices", {
      params: { path: { price_list_id: row.price_list_id } },
      body: { nomenclature_id: target.id, price },
    });

    if (!response.ok) {
      pricesError.value = "Не удалось сохранить цену";
      return;
    }

    await openPrices(target);
  } finally {
    priceSaving.value = null;
  }
}
</script>

<style scoped>
.page__error {
  margin-bottom: 16px;
}

.pager {
  margin-top: 18px;
  justify-content: flex-end;
}

.hint {
  margin-left: 10px;
  color: #909399;
  font-size: 12px;
}

.form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0 16px;
}

.photo {
  display: flex;
  gap: 16px;
  align-items: flex-start;
}

.photo__preview {
  display: grid;
  width: 132px;
  height: 99px;
  flex: none;
  place-items: center;
  overflow: hidden;
  border: 1px solid var(--el-border-color);
  border-radius: 8px;
  background: var(--el-fill-color-light);
  color: var(--el-text-color-placeholder);
  font-size: 12px;
}

.photo__preview img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.photo__controls {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}
</style>
