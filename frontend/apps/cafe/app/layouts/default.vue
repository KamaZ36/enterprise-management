<template>
  <div class="shell">
    <header class="top">
      <div class="wrap top__inner">
        <NuxtLink to="/" class="brand" aria-label="Мясная деревня — меню кафе">
          <span class="brand-mark" aria-hidden="true">МД</span>
          <span class="brand__text">
            <span class="brand__name">Мясная деревня</span>
            <span class="brand__tagline">кафе · самовывоз</span>
          </span>
        </NuxtLink>

        <nav class="nav" aria-label="Навигация">
          <NuxtLink to="/" class="is-active">Меню</NuxtLink>
          <a :href="landingUrl">Магазины</a>
          <a :href="`${landingUrl}#company`">О компании</a>
          <a :href="`${landingUrl}#contacts`">Контакты</a>
        </nav>

        <div class="top__right">
          <select
            v-if="cafes.length > 1"
            class="select"
            aria-label="Выбор кафе"
            :value="active?.code ?? ''"
            @change="onSelect"
          >
            <option v-for="cafe in cafes" :key="cafe.id" :value="cafe.code">
              {{ cafe.name }}
            </option>
          </select>

          <button
            v-if="isAuthenticated"
            class="button button--ghost button--small top-button"
            type="button"
            @click="logout"
          >
            <AppIcon name="user" :size="17" />
            Выйти
          </button>
          <button
            v-else
            class="button button--ghost button--small top-button"
            type="button"
            @click="showAuthModal"
          >
            <AppIcon name="user" :size="17" />
            Войти
          </button>

          <NuxtLink
            to="/cart"
            class="button button--small top-button"
            :class="{ 'is-bumped': bump }"
          >
            <AppIcon name="cart" :size="17" />
            Корзина<template v-if="count"> · {{ count }}</template>
          </NuxtLink>
        </div>
      </div>
    </header>

    <main class="main">
      <slot />
    </main>

    <footer class="bottom">
      <div class="wrap footer-grid">
        <div class="footer-brand">
          <div class="footer-brand__logo">
            <span class="brand-mark" aria-hidden="true">МД</span>
            <span class="footer-brand__name">Мясная деревня</span>
          </div>
          <p>
            Кафе при собственном производстве. Мясные блюда из нашей продукции
            и другие позиции на каждый день.
          </p>
        </div>

        <div class="footer-col">
          <h3>Кафе</h3>
          <ul>
            <li><NuxtLink to="/">Меню</NuxtLink></li>
            <li><NuxtLink to="/cart">Корзина</NuxtLink></li>
            <li><NuxtLink to="/orders">Мои заказы</NuxtLink></li>
          </ul>
        </div>

        <div class="footer-col">
          <h3>Мясная деревня</h3>
          <ul>
            <li><a :href="landingUrl">На главную</a></li>
            <li><a :href="`${landingUrl}#shops`">Магазины</a></li>
            <li><NuxtLink to="/legal">Реквизиты</NuxtLink></li>
          </ul>
        </div>

        <div class="footer-col">
          <h3>Контакты</h3>
          <ul class="footer-contacts">
            <li>
              <AppIcon name="phone" :size="15" />
              <span>{{ company.phone || "Укажите телефон" }}</span>
            </li>
            <li>
              <AppIcon name="pin" :size="15" />
              <span>{{ company.address || "Укажите адрес" }}</span>
            </li>
            <li>
              <AppIcon name="clock" :size="15" />
              <span>{{ company.hours || "Укажите часы работы" }}</span>
            </li>
          </ul>
        </div>
      </div>

      <div class="wrap footer-bottom">
        <p>© {{ new Date().getFullYear() }} Мясная деревня</p>
        <p>
          {{ company.legalName }} · ИНН {{ company.inn }} · ОГРНИП
          {{ company.ogrnip }}
        </p>
      </div>
    </footer>

    <AuthModal />
  </div>
</template>

<script setup lang="ts">
import { company } from "~/utils/company";

const api = useApi();
const config = useRuntimeConfig();
const landingUrl = String(config.public.landingUrl);

const { cafes, active, select, code } = useCafe();
const { count, clear } = useCart();
const { isAuthenticated, clear: clearSession } = useSession();
const { sync } = useCartServer();
const { show: showAuthModal } = useAuthModal();

const bump = ref(false);
let bumpTimer: ReturnType<typeof setTimeout> | undefined;

watch(count, (value, previous) => {
  if (value <= previous) {
    return;
  }

  bump.value = true;
  clearTimeout(bumpTimer);
  bumpTimer = setTimeout(() => {
    bump.value = false;
  }, 450);
});

onBeforeUnmount(() => clearTimeout(bumpTimer));

function onSelect(event: Event): void {
  const value = (event.target as HTMLSelectElement).value;
  const cafe = cafes.value.find((item) => item.code === value);
  if (!cafe) {
    return;
  }

  select(cafe);

  clear();
}

async function logout(): Promise<void> {
  await api.POST("/api/auth/logout", {});
  clearSession();
  await navigateTo("/");
}

watch(
  [cafes, code],
  () => {
    if (active.value && code.value !== active.value.code) {
      select(active.value);
    }
  },
  { immediate: true },
);

// После входа или смены кафе сводим локальную корзину с серверной.
watch(
  [() => active.value?.id, isAuthenticated],
  () => {
    void sync();
  },
  { immediate: true },
);
</script>
