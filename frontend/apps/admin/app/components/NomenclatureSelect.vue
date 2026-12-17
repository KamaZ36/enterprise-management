<template>
  <el-select
    :model-value="model || undefined"
    filterable
    remote
    :remote-method="onRemoteMethod"
    :reserve-keyword="false"
    :clearable="clearable"
    :placeholder="placeholder"
    :loading="loading"
    loading-text="Загрузка…"
    :disabled="disabled"
    :size="size"
    @update:model-value="onUpdate"
    @visible-change="onVisibleChange"
  >
    <el-option
      v-for="item in displayOptions"
      :key="item.id"
      :label="optionLabel(item)"
      :value="item.id"
    />
    <template #empty>
      <div class="nomenclature-select__empty">
        <template v-if="query">Ничего не найдено</template>
        <template v-else>Начните вводить название или артикул</template>
      </div>
    </template>
  </el-select>
</template>

<script setup lang="ts">
import type { components } from "@md/api-client";

type Nomenclature = components["schemas"]["NomenclatureSchema"];

withDefaults(
  defineProps<{
    placeholder?: string;
    clearable?: boolean;
    disabled?: boolean;
    size?: "large" | "default" | "small";
  }>(),
  {
    placeholder: "Начните вводить название или артикул",
  },
);

const model = defineModel<string>({ default: "" });
const emit = defineEmits<{ change: [value: string] }>();

const api = useApi();
const options = ref<Nomenclature[]>([]);
const selected = ref<Nomenclature | null>(null);
const query = ref("");
const loading = ref(false);

let searchTimer: ReturnType<typeof setTimeout> | undefined;
let requestId = 0;

const displayOptions = computed(() => {
  if (
    selected.value &&
    !options.value.some((item) => item.id === selected.value?.id)
  ) {
    return [selected.value, ...options.value];
  }

  return options.value;
});

function optionLabel(item: Nomenclature): string {
  return item.sku ? `${item.name} · ${item.sku}` : item.name;
}

async function runSearch(value: string): Promise<void> {
  const search = value.trim();
  const id = ++requestId;
  loading.value = true;

  try {
    const { data, response } = await api.GET("/api/catalog/nomenclatures", {
      params: { query: { search: search || undefined, limit: 20 } },
    });

    if (id !== requestId) {
      return;
    }

    if (response.ok && data) {
      options.value = data.items;
      if (selected.value) {
        selected.value =
          data.items.find((item) => item.id === selected.value?.id) ??
          selected.value;
      }
    }
  } finally {
    if (id === requestId) {
      loading.value = false;
    }
  }
}

function onRemoteMethod(value: string): void {
  query.value = value.trim();
  if (searchTimer) {
    clearTimeout(searchTimer);
  }

  searchTimer = setTimeout(() => {
    void runSearch(query.value);
  }, 200);
}

function onVisibleChange(visible: boolean): void {
  if (visible && !options.value.length && !loading.value) {
    query.value = "";
    void runSearch("");
  }
}

function onUpdate(value: string | null | undefined): void {
  const next = typeof value === "string" ? value : "";

  if (next) {
    selected.value =
      options.value.find((item) => item.id === next) ??
      (selected.value?.id === next ? selected.value : null);
  } else {
    selected.value = null;
  }

  model.value = next;
  emit("change", next);
}

watch(model, (value) => {
  if (!value) {
    selected.value = null;
  }
});

onBeforeUnmount(() => {
  if (searchTimer) {
    clearTimeout(searchTimer);
  }
});
</script>

<style scoped>
.nomenclature-select__empty {
  padding: 8px 12px;
  color: #909399;
  font-size: 13px;
  text-align: center;
}
</style>
