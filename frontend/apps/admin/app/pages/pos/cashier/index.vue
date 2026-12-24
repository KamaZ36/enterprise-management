<template>
  <div class="page cashier">
    <div class="cashier__head">
      <div>
        <h1 class="page__title">Ручная касса</h1>
        <p class="page__subtitle">
          Продажа без кассы DoKa: цена берётся из прайс-листа точки, товар
          списывается со склада по партиям. Ошибочную продажу можно отменить —
          товар вернётся на склад.
        </p>
      </div>

      <div class="cashier__point">
        <span class="muted">Точка продажи</span>
        <el-select
          v-model="orgUnitId"
          :loading="locationsPending"
          placeholder="Выберите точку"
          style="width: 280px"
          @change="onPointChange"
        >
          <el-option
            v-for="location in locations"
            :key="location.id"
            :label="location.name"
            :value="location.id"
          />
        </el-select>
      </div>
    </div>

    <el-alert
      v-if="!canSell"
      title="Режим просмотра"
      description="Для проведения и отмены продаж нужно право pos.manual_sale_manage."
      type="info"
      :closable="false"
      show-icon
      class="page__error"
    />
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

    <el-alert
      v-if="locationsReady && !locations.length"
      title="Нет доступных точек для ручной кассы"
      description="Обратитесь к администратору: нужно право pos.manual_sale_read или pos.manual_sale_manage на складской точке."
      type="warning"
      :closable="false"
      show-icon
    />

    <div v-else class="cashier__grid">
      <section class="cashier__catalog">
        <el-card shadow="never">
          <template #header>
            <div class="card-header">
              <span>Товары точки</span>
              <el-tag type="info" effect="plain" size="small">
                {{ products.length }}
              </el-tag>
              <el-input
                v-model="search"
                class="search-input"
                placeholder="Название, артикул, категория"
                clearable
              />
              <el-button :loading="assortmentPending" @click="loadAssortment">
                Обновить
              </el-button>
            </div>
          </template>

          <div v-loading="assortmentPending" class="product-list">
            <el-empty
              v-if="!products.length && !assortmentPending"
              description="Товаров к продаже нет: проверьте прайс-лист точки и стоп-лист"
            />

            <button
              v-for="product in products"
              :key="product.nomenclature_id"
              type="button"
              class="product-row"
              :disabled="!canSell"
              @click="addToCart(product)"
            >
              <span class="product-row__thumb">
                <img
                  v-if="product.image_url"
                  :src="product.image_url"
                  :alt="product.name"
                />
                <span v-else>{{ product.name.slice(0, 1).toUpperCase() }}</span>
              </span>
              <span class="product-row__main">
                <span class="product-row__name">{{ product.name }}</span>
                <span class="product-row__meta">
                  <span class="mono">{{ product.sku }}</span>
                  <span v-if="product.category_name">
                    · {{ product.category_name }}
                  </span>
                </span>
              </span>
              <span class="product-row__price">
                {{ formatKopecks(product.price_kopecks) }}
                <span class="product-row__unit">/ {{ label(UNITS, product.unit) }}</span>
              </span>
              <span class="product-row__add">+</span>
            </button>
          </div>
        </el-card>
      </section>

      <aside class="cashier__side">
        <el-card shadow="never" class="cart-card">
          <template #header>
            <div class="card-header">
              <span>Корзина</span>
              <el-tag v-if="cart.length" type="success" effect="plain" size="small">
                {{ cart.length }} поз.
              </el-tag>
              <el-button
                v-if="cart.length"
                class="push-right"
                text
                size="small"
                @click="cart = []"
              >
                Очистить
              </el-button>
            </div>
          </template>

          <div v-if="!cart.length" class="cart-empty muted">
            Нажмите на товар слева, чтобы добавить его в продажу.
          </div>

          <div v-else class="cart-list">
            <div
              v-for="item in cart"
              :key="item.nomenclature_id"
              class="cart-row"
            >
              <div class="cart-row__head">
                <div class="cart-row__title">
                  <div>{{ item.name }}</div>
                  <div class="muted">
                    {{ formatKopecks(item.price_kopecks) }} /
                    {{ label(UNITS, item.unit) }}
                  </div>
                </div>
                <el-button
                  text
                  type="danger"
                  size="small"
                  @click="removeFromCart(item.nomenclature_id)"
                >
                  Убрать
                </el-button>
              </div>
              <div class="cart-row__controls">
                <el-input-number
                  v-model="item.quantity"
                  :min="0.001"
                  :step="1"
                  :precision="3"
                  size="small"
                  controls-position="right"
                  style="width: 130px"
                />
                <span class="cart-row__sum">
                  {{ formatKopecks(lineTotal(item)) }}
                </span>
              </div>
            </div>
          </div>

          <div class="cart-total">
            <span>Итого</span>
            <strong>{{ formatKopecks(cartTotal) }}</strong>
          </div>

          <el-button
            type="primary"
            size="large"
            class="cart-submit"
            :disabled="!canSell || !orgUnitId || !cart.length"
            :loading="submitting"
            @click="submitSale"
          >
            Провести продажу
          </el-button>
        </el-card>

        <el-card shadow="never" class="sales-card">
          <template #header>
            <div class="card-header">
              <span>Последние продажи</span>
              <el-button
                class="push-right"
                text
                size="small"
                :loading="salesPending"
                @click="loadSales"
              >
                Обновить
              </el-button>
            </div>
          </template>

          <div v-loading="salesPending" class="sales-list">
            <div v-if="!sales.length" class="cart-empty muted">
              Продаж по этой точке ещё нет.
            </div>

            <div v-for="sale in sales" :key="sale.id" class="sale-row">
              <div class="sale-row__head">
                <div>
                  <strong>{{ formatKopecks(sale.total_kopecks) }}</strong>
                  <span class="muted"> · {{ formatDate(sale.occurred_at) }}</span>
                </div>
                <el-tag
                  :type="sale.status === 'posted' ? 'success' : 'info'"
                  effect="light"
                  size="small"
                >
                  {{ sale.status === "posted" ? "Проведена" : "Отменена" }}
                </el-tag>
              </div>
              <div class="sale-row__lines">
                <div v-for="line in sale.lines" :key="line.nomenclature_id">
                  {{ line.nomenclature_name ?? "Товар" }} —
                  {{ formatQuantity(line.quantity, 3) }}
                  <span v-if="line.quantity" class="muted">
                    × {{ formatKopecks(line.price_kopecks) }}
                  </span>
                </div>
              </div>
              <div v-if="sale.status === 'posted' && canSell" class="sale-row__actions">
                <el-button
                  text
                  type="danger"
                  size="small"
                  :loading="cancellingId === sale.id"
                  @click="cancelSale(sale)"
                >
                  Отменить продажу
                </el-button>
              </div>
            </div>
          </div>
        </el-card>
      </aside>
    </div>
  </div>
</template>

<script setup lang="ts">
import { formatKopecks, formatQuantity } from "@md/money";
import type { components } from "@md/api-client";
import { ElMessage, ElMessageBox } from "element-plus";

import { CAN } from "~/utils/access";
import { UNITS, label } from "~/utils/labels";

definePageMeta({ permissions: CAN.posCashierOpen });

type PosLocation = components["schemas"]["PosLocationSchema"];
type ManualProduct = components["schemas"]["PosManualSaleProductSchema"];
type ManualSale = components["schemas"]["PosManualSaleSchema"];

type CartItem = {
  nomenclature_id: string;
  name: string;
  sku: string;
  unit: string;
  price_kopecks: number;
  quantity: number;
};

const api = useApi();
const { can } = useCurrentUser();

const canSell = computed(() => can("pos.manual_sale_manage"));

const locations = ref<PosLocation[]>([]);
const locationsPending = ref(false);
const locationsReady = ref(false);
const orgUnitId = ref("");

const products = ref<ManualProduct[]>([]);
const assortmentPending = ref(false);
const search = ref("");

const cart = ref<CartItem[]>([]);
const submitting = ref(false);

const sales = ref<ManualSale[]>([]);
const salesPending = ref(false);
const cancellingId = ref<string | null>(null);

const error = ref("");
const notice = ref("");

let searchTimer: ReturnType<typeof setTimeout> | null = null;
let assortmentSeq = 0;

function reasonOf(status: number, body: unknown, fallback: string): string {
  const message = (body as { message?: string } | undefined)?.message;
  if (message) return message;
  if (status === 403) return "Нет прав на это действие";
  if (status === 404) return "Точка или продажа не найдены";
  if (status === 422) return "Проверьте состав продажи";
  return `${fallback}: ${status}`;
}

function formatDate(value: string): string {
  return new Date(value).toLocaleString("ru-RU", {
    dateStyle: "short",
    timeStyle: "short",
  });
}

function lineTotal(item: CartItem): number {
  return Math.floor(item.quantity * item.price_kopecks + 0.5);
}

const cartTotal = computed(() =>
  cart.value.reduce((sum, item) => sum + lineTotal(item), 0),
);

function addToCart(product: ManualProduct): void {
  if (!canSell.value) return;

  const existing = cart.value.find(
    (item) => item.nomenclature_id === product.nomenclature_id,
  );
  if (existing) {
    existing.quantity = Number((existing.quantity + 1).toFixed(3));
    return;
  }

  cart.value.push({
    nomenclature_id: product.nomenclature_id,
    name: product.name,
    sku: product.sku,
    unit: product.unit,
    price_kopecks: product.price_kopecks,
    quantity: 1,
  });
}

function removeFromCart(nomenclatureId: string): void {
  cart.value = cart.value.filter(
    (item) => item.nomenclature_id !== nomenclatureId,
  );
}

async function loadLocations(): Promise<void> {
  locationsPending.value = true;
  error.value = "";

  try {
    const { data, response, error: failure } = await api.GET(
      "/api/pos/manual-sales/locations",
      {},
    );

    if (!response.ok || !data) {
      throw new Error(
        reasonOf(response.status, failure, "Не удалось загрузить точки"),
      );
    }

    locations.value = data;
    if (!orgUnitId.value && data.length) {
      orgUnitId.value = data[0]!.id;
      await Promise.all([loadAssortment(), loadSales()]);
    }
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : "Ошибка загрузки";
    locations.value = [];
  } finally {
    locationsPending.value = false;
    locationsReady.value = true;
  }
}

async function loadAssortment(): Promise<void> {
  if (!orgUnitId.value) {
    products.value = [];
    return;
  }

  const seq = ++assortmentSeq;
  assortmentPending.value = true;

  try {
    const { data, response, error: failure } = await api.GET(
      "/api/pos/manual-sales/assortment",
      {
        params: {
          query: {
            org_unit_id: orgUnitId.value,
            search: search.value.trim() || undefined,
          },
        },
      },
    );

    if (seq !== assortmentSeq) return;

    if (!response.ok || !data) {
      throw new Error(
        reasonOf(response.status, failure, "Не удалось загрузить товары"),
      );
    }

    products.value = data;
  } catch (cause) {
    if (seq !== assortmentSeq) return;
    error.value = cause instanceof Error ? cause.message : "Ошибка загрузки";
    products.value = [];
  } finally {
    if (seq === assortmentSeq) {
      assortmentPending.value = false;
    }
  }
}

async function loadSales(): Promise<void> {
  if (!orgUnitId.value) {
    sales.value = [];
    return;
  }

  salesPending.value = true;

  try {
    const { data, response, error: failure } = await api.GET(
      "/api/pos/manual-sales",
      {
        params: {
          query: { org_unit_id: orgUnitId.value, limit: 20 },
        },
      },
    );

    if (!response.ok || !data) {
      throw new Error(
        reasonOf(response.status, failure, "Не удалось загрузить продажи"),
      );
    }

    sales.value = data;
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : "Ошибка загрузки";
    sales.value = [];
  } finally {
    salesPending.value = false;
  }
}

async function onPointChange(): Promise<void> {
  error.value = "";
  notice.value = "";
  cart.value = [];
  search.value = "";
  await Promise.all([loadAssortment(), loadSales()]);
}

async function submitSale(): Promise<void> {
  if (!canSell.value || !orgUnitId.value || !cart.value.length) return;

  submitting.value = true;
  error.value = "";
  notice.value = "";

  try {
    const { data, response, error: failure } = await api.POST(
      "/api/pos/manual-sales",
      {
        body: {
          org_unit_id: orgUnitId.value,
          lines: cart.value.map((item) => ({
            nomenclature_id: item.nomenclature_id,
            quantity: item.quantity,
          })),
        },
      },
    );

    if (!response.ok || !data) {
      throw new Error(
        reasonOf(response.status, failure, "Не удалось провести продажу"),
      );
    }

    cart.value = [];
    notice.value = `Продажа проведена: ${formatKopecks(data.total_kopecks)}`;
    ElMessage.success("Продажа проведена");
    await loadSales();
  } catch (cause) {
    error.value =
      cause instanceof Error ? cause.message : "Ошибка проведения продажи";
  } finally {
    submitting.value = false;
  }
}

async function cancelSale(sale: ManualSale): Promise<void> {
  if (!canSell.value) return;

  try {
    await ElMessageBox.confirm(
      `Отменить продажу на ${formatKopecks(sale.total_kopecks)}? Товар вернётся на склад по исходным партиям.`,
      "Отмена продажи",
      {
        confirmButtonText: "Отменить продажу",
        cancelButtonText: "Оставить",
        type: "warning",
      },
    );
  } catch {
    return;
  }

  cancellingId.value = sale.id;
  error.value = "";
  notice.value = "";

  try {
    const { data, response, error: failure } = await api.POST(
      "/api/pos/manual-sales/{receipt_id}/cancel",
      { params: { path: { receipt_id: sale.id } } },
    );

    if (!response.ok || !data) {
      throw new Error(
        reasonOf(response.status, failure, "Не удалось отменить продажу"),
      );
    }

    notice.value = "Продажа отменена, товар возвращён на склад";
    ElMessage.success("Продажа отменена");
    await loadSales();
  } catch (cause) {
    error.value =
      cause instanceof Error ? cause.message : "Ошибка отмены продажи";
  } finally {
    cancellingId.value = null;
  }
}

watch(search, () => {
  if (searchTimer) {
    clearTimeout(searchTimer);
  }
  searchTimer = setTimeout(() => {
    void loadAssortment();
  }, 250);
});

onMounted(async () => {
  await loadLocations();
});

onBeforeUnmount(() => {
  if (searchTimer) {
    clearTimeout(searchTimer);
    searchTimer = null;
  }
});
</script>

<style scoped>
.cashier__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}

.cashier__point {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 12px;
}

.cashier__grid {
  display: grid;
  grid-template-columns: minmax(0, 1.55fr) minmax(350px, 1fr);
  gap: 16px;
  align-items: start;
}

.card-header {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 600;
  flex-wrap: wrap;
}

.search-input {
  width: 280px;
  margin-left: auto;
}

.push-right {
  margin-left: auto;
}

.product-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: calc(100vh - 300px);
  min-height: 220px;
  overflow-y: auto;
  padding-right: 4px;
}

.product-row {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  padding: 10px 12px;
  border: 1px solid var(--md-border);
  border-radius: 8px;
  background: #fff;
  text-align: left;
  cursor: pointer;
  font: inherit;
  color: inherit;
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}

.product-row:hover:not(:disabled) {
  border-color: var(--el-color-primary);
  box-shadow: 0 2px 8px rgba(64, 158, 255, 0.12);
}

.product-row:disabled {
  cursor: default;
  opacity: 0.75;
}

.product-row__thumb {
  display: flex;
  align-items: center;
  justify-content: center;
  flex: 0 0 42px;
  width: 42px;
  height: 42px;
  border-radius: 8px;
  background: #eef5ff;
  color: #409eff;
  font-weight: 700;
  overflow: hidden;
}

.product-row__thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.product-row__main {
  display: flex;
  flex-direction: column;
  min-width: 0;
  flex: 1;
}

.product-row__name {
  font-weight: 600;
  line-height: 1.35;
}

.product-row__meta {
  color: var(--el-text-color-secondary);
  font-size: 12px;
  margin-top: 2px;
}

.product-row__price {
  white-space: nowrap;
  font-weight: 600;
}

.product-row__unit {
  color: var(--el-text-color-secondary);
  font-size: 12px;
  font-weight: 400;
}

.product-row__add {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: var(--el-color-primary-light-9);
  color: var(--el-color-primary);
  font-size: 20px;
  line-height: 1;
}

.cashier__side {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.cart-empty {
  padding: 14px 0;
  font-size: 13px;
  line-height: 1.5;
}

.cart-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: 38vh;
  overflow-y: auto;
}

.cart-row {
  border-bottom: 1px solid var(--md-border);
  padding-bottom: 10px;
}

.cart-row:last-child {
  border-bottom: none;
  padding-bottom: 0;
}

.cart-row__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
}

.cart-row__title {
  font-size: 13px;
  line-height: 1.35;
}

.cart-row__controls {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-top: 6px;
}

.cart-row__sum {
  font-weight: 600;
  white-space: nowrap;
}

.cart-total {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin: 14px 0;
  padding-top: 12px;
  border-top: 1px solid var(--md-border);
  font-size: 16px;
}

.cart-total strong {
  font-size: 22px;
}

.cart-submit {
  width: 100%;
}

.sales-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
  max-height: 44vh;
  overflow-y: auto;
}

.sale-row {
  border-bottom: 1px solid var(--md-border);
  padding-bottom: 10px;
}

.sale-row:last-child {
  border-bottom: none;
  padding-bottom: 0;
}

.sale-row__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.sale-row__lines {
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.5;
  color: var(--el-text-color-regular);
}

.sale-row__actions {
  margin-top: 2px;
  text-align: right;
}

.muted {
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.mono {
  font-family: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 11px;
}

@media (max-width: 1150px) {
  .cashier__grid {
    grid-template-columns: 1fr;
  }

  .product-list {
    max-height: 50vh;
  }

  .sales-list {
    max-height: none;
  }
}
</style>
