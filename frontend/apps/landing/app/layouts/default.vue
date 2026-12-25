<template>
  <div class="shell">
    <header class="top">
      <div class="wrap top__inner">
        <NuxtLink to="/" class="brand" aria-label="Мясная деревня — на главную">
          <span class="brand-mark" aria-hidden="true">МД</span>
          <span class="brand__text">
            <span class="brand__name">Мясная деревня</span>
            <span class="brand__tagline">производство · кафе · магазины</span>
          </span>
        </NuxtLink>

        <nav
          class="nav"
          :class="{ 'nav--open': menuOpen }"
          aria-label="Главное меню"
          @click="menuOpen = false"
        >
          <a :href="cafeAppUrl">Кафе</a>
          <a href="/#shops">Магазины</a>
          <a href="/#company">О компании</a>
          <a href="/#contacts">Контакты</a>
        </nav>

        <div class="top__right">
          <a :href="cafeAppUrl" class="button button--small">Меню кафе</a>

          <button
            class="burger"
            type="button"
            :aria-expanded="menuOpen"
            aria-label="Меню"
            @click="menuOpen = !menuOpen"
          >
            <AppIcon :name="menuOpen ? 'close' : 'menu'" />
          </button>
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
            Собственное производство колбас, мясных деликатесов и
            полуфабрикатов. Кафе и фирменные магазины.
          </p>
        </div>

        <div class="footer-col">
          <h3>Разделы</h3>
          <ul>
            <li><a :href="cafeAppUrl">Кафе</a></li>
            <li><a href="/#shops">Магазины</a></li>
            <li><a href="/#company">О компании</a></li>
            <li><a href="/#contacts">Контакты</a></li>
          </ul>
        </div>

        <div class="footer-col">
          <h3>Покупателям</h3>
          <ul>
            <li><a :href="cafeAppUrl">Меню кафе</a></li>
            <li><NuxtLink to="/legal">Реквизиты</NuxtLink></li>
          </ul>
        </div>

        <div class="footer-col">
          <h3>Контакты</h3>
          <ul class="footer-contacts">
            <li>
              <AppIcon name="phone" :size="15" />
              <span>{{ footerPhone || "Укажите телефон" }}</span>
            </li>
            <li>
              <AppIcon name="pin" :size="15" />
              <span>{{ footerAddress || "Укажите адрес" }}</span>
            </li>
            <li>
              <AppIcon name="clock" :size="15" />
              <span>{{ footerHours || "Укажите часы работы" }}</span>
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
  </div>
</template>

<script setup lang="ts">
import { company } from "~/utils/company";
import { formatWorkingHours, locationHasOpenUnit } from "~/utils/locations";

const menuOpen = ref(false);
const config = useRuntimeConfig();
const cafeAppUrl = String(config.public.cafeAppUrl);
const { locations } = useLocations();

const footerLocation = computed(
  () =>
    locations.value.find((location) => locationHasOpenUnit(location)) ??
    locations.value[0] ??
    null,
);

const footerUnit = computed(() => {
  const location = footerLocation.value;
  if (!location) {
    return null;
  }

  return (
    location.units.find(
      (unit) => unit.type === "shop" && unit.status === "open",
    ) ??
    location.units.find((unit) => unit.status === "open") ??
    location.units[0] ??
    null
  );
});

const footerPhone = computed(
  () => footerUnit.value?.phone_number || company.phone,
);

const footerAddress = computed(
  () => footerLocation.value?.address || company.address,
);

const footerHours = computed(() => {
  const unit = footerUnit.value;
  if (unit?.status === "open" && unit.working_hours.length) {
    return formatWorkingHours(unit.working_hours);
  }

  return company.hours;
});
</script>
