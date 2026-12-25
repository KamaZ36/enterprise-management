<template>
  <div>
    <section class="hero">
      <img
        class="hero__image"
        src="/hero.jpg"
        width="1920"
        height="1080"
        alt="Мясные деликатесы «Мясной деревни»"
        fetchpriority="high"
      />
      <div class="hero__shade" aria-hidden="true"></div>

      <div class="float-badge">
        <span class="float-badge__dot" aria-hidden="true"></span>
        Своё производство
      </div>

      <div class="wrap hero__inner">
        <div class="hero__content">
          <p class="hero__eyebrow">
            Собственное производство · кафе · магазины
          </p>
          <h1 class="hero__title">Мясная <em>деревня</em></h1>
          <p class="hero__lead">
            Производим колбасные изделия и мясные деликатесы, готовим в своём
            кафе и продаём продукцию в собственных магазинах.
          </p>

          <div class="hero__actions">
            <a href="#shops" class="button">Найти магазины</a>
            <a :href="cafeAppUrl" class="button button--ghost">
              Смотреть меню кафе
            </a>
          </div>

          <ul class="hero__pillars">
            <li>
              <strong>Колбасы</strong>
              <span>и мясные деликатесы</span>
            </li>
            <li>
              <strong>Полуфабрикаты</strong>
              <span>для домашнего стола</span>
            </li>
            <li>
              <strong>Кафе</strong>
              <span>и фирменные магазины</span>
            </li>
          </ul>
        </div>
      </div>
    </section>

    <section class="section" id="company">
      <div class="wrap">
        <div class="section-head">
          <p class="eyebrow">О компании</p>
          <h2 class="section-head__title">
            Традиции, которые мы сохраняем
          </h2>
        </div>

        <div class="about-split">
          <div v-reveal class="paper-card about-card">
            <p class="about-card__lead">
              «Мясная деревня» выросла из небольшого производства: начинали с
              колбасных изделий и мясных деликатесов, а сегодня у нас своё
              производство, кафе и магазины.
            </p>
            <p>
              Рецепты собирали по крупицам и не меняем их ради скорости — варим,
              коптим и готовим так, как делали бы для своей семьи. Нам важно,
              чтобы на вашем столе была понятная еда: с честным составом и
              знакомым вкусом.
            </p>
            <a href="#contacts" class="button button--outline button--small">
              Связаться с нами
            </a>
          </div>

          <figure v-reveal="120" class="about-visual">
            <img
              src="/photos/building.webp"
              width="1280"
              height="960"
              alt="Здание «Мясной деревни»: магазин и кафе"
              loading="lazy"
              decoding="async"
            />
            <figcaption class="about-visual__caption">
              <span class="about-visual__name">Мясная деревня</span>
              <span class="about-visual__sub">
                производство · кафе · магазины
              </span>
            </figcaption>
          </figure>
        </div>
      </div>
    </section>

    <section class="section section--soft" id="directions">
      <div class="wrap">
        <div class="section-head">
          <p class="eyebrow">Направления</p>
          <h2 class="section-head__title">Производство, кафе и магазины</h2>
          <p class="section-head__lead">
            Всё, что мы делаем, можно попробовать в наших магазинах и кафе.
          </p>
        </div>

        <div class="directions">
          <article
            v-for="(item, index) in directions"
            :key="item.title"
            v-reveal="index * 90"
            class="direction"
          >
            <div class="direction__icon">
              <AppIcon :name="item.icon" />
            </div>
            <h3 class="direction__title">{{ item.title }}</h3>
            <p class="direction__text">{{ item.text }}</p>
          </article>
        </div>
      </div>
    </section>

    <section class="section" id="cafe">
      <div class="wrap split">
        <figure v-reveal="120" class="photo">
          <img
            src="/photos/cafe-1.jpg"
            width="960"
            height="1280"
            alt="Зал кафе «Мясная деревня»"
            loading="lazy"
            decoding="async"
          />
        </figure>

        <div v-reveal class="paper-card split__text">
          <p class="eyebrow">Кафе</p>
          <h2 class="split__title">Наше кафе</h2>
          <p class="muted">
            В меню — мясные блюда собственного производства и другие позиции на
            каждый день. Заглядывайте на обед или приходите провести время за
            хорошей едой.
          </p>

          <ul class="feature-list">
            <li v-for="item in cafeFeatures" :key="item.title">
              <span class="feature-list__icon">
                <AppIcon :name="item.icon" />
              </span>
              <span>{{ item.title }}</span>
            </li>
          </ul>

          <a :href="cafeAppUrl" class="button">Меню кафе</a>
        </div>
      </div>
    </section>

    <section class="section section--soft" id="shops">
      <div class="wrap split split--reverse">
        <div v-reveal class="paper-card split__text">
          <p class="eyebrow">Магазины</p>
          <h2 class="split__title">Наши магазины</h2>
          <p class="muted">
            В наших магазинах представлена продукция собственного производства:
            колбасы, мясные деликатесы и другие изделия. Выбирайте продукты для
            повседневного стола и особых случаев.
          </p>

          <ul class="feature-list">
            <li v-for="item in shopFeatures" :key="item.title">
              <span class="feature-list__icon">
                <AppIcon :name="item.icon" />
              </span>
              <span>{{ item.title }}</span>
            </li>
          </ul>

          <a href="#contacts" class="button button--outline">
            Найти магазин
          </a>
        </div>

        <figure v-reveal="120" class="photo">
          <img
            src="/photos/shop-1.jpg"
            width="1050"
            height="1400"
            alt="Магазин «Мясная деревня»"
            loading="lazy"
            decoding="async"
          />
        </figure>
      </div>
    </section>

    <section class="section" id="contacts">
      <div class="wrap">
        <div class="section-head">
          <p class="eyebrow">Контакты</p>
          <h2 class="section-head__title">Как нас найти</h2>
          <p v-if="locations.length > 1" class="section-head__lead">
            Адреса, часы работы и статус открытия точек «Мясной деревни».
          </p>
        </div>

        <p v-if="pending && !locations.length" class="section-loading">
          Загружаем адреса…
        </p>

        <template v-else-if="locations.length">
          <div class="locations">
            <article
              v-for="(location, index) in locations"
              :key="location.key"
              v-reveal="index * 80"
              class="location-card"
            >
              <div class="location-card__head">
                <div class="location-card__icon">
                  <AppIcon name="store" />
                </div>
                <div class="location-card__info">
                  <h3 class="location-card__title">{{ location.name }}</h3>
                  <p class="location-card__address">
                    {{ location.address || "Адрес уточняется" }}
                  </p>
                </div>
                <span
                  v-if="locationAllComingSoon(location)"
                  class="location-card__badge"
                >
                  Скоро открытие
                </span>
              </div>

              <div class="location-card__units">
                <div
                  v-for="unit in location.units"
                  :key="unit.id"
                  class="location-unit"
                >
                  <div class="location-unit__top">
                    <span class="location-unit__type">
                      {{ unitTypeLabel(unit.type) }}
                    </span>
                    <span
                      v-if="!locationAllComingSoon(location)"
                      class="location-unit__status"
                      :class="{
                        'location-unit__status--open': unit.status === 'open',
                      }"
                    >
                      {{
                        unit.status === "coming_soon"
                          ? "Скоро открытие"
                          : "Открыто"
                      }}
                    </span>
                  </div>

                  <p
                    v-if="
                      unit.name !== location.name &&
                      unit.name !== unitTypeLabel(unit.type)
                    "
                    class="location-unit__name"
                  >
                    {{ unit.name }}
                  </p>

                  <p class="location-unit__row">
                    <AppIcon name="clock" :size="15" />
                    <span v-if="unit.status === 'coming_soon'">
                      {{
                        unit.opening_date
                          ? `Открытие: ${formatOpeningDate(unit.opening_date)}`
                          : "Дата открытия уточняется"
                      }}
                    </span>
                    <span v-else>
                      {{ formatWorkingHours(unit.working_hours) }}
                    </span>
                  </p>

                  <p v-if="unit.phone_number" class="location-unit__row">
                    <AppIcon name="phone" :size="15" />
                    <a
                      :href="`tel:${unit.phone_number.replace(/[^+\d]/g, '')}`"
                    >
                      {{ unit.phone_number }}
                    </a>
                  </p>
                </div>
              </div>

              <a
                v-if="locationMapUrl(location)"
                :href="locationMapUrl(location)"
                target="_blank"
                rel="noopener"
                class="button button--outline button--small location-card__route"
              >
                Маршрут
              </a>
            </article>
          </div>

          <div v-reveal="120" class="map">
            <span class="map__pin"><AppIcon name="pin" /></span>
            <span class="map__title">Карта проезда</span>
            <span v-if="primaryLocation?.address" class="map__hint">
              {{ primaryLocation.address }}
            </span>
            <a
              v-if="primaryLocationMapUrl"
              :href="primaryLocationMapUrl"
              target="_blank"
              rel="noopener"
              class="button button--outline button--small map__link"
            >
              Открыть в Яндекс.Картах
            </a>
            <span v-else class="map__hint">
              Здесь появится карта, когда будет указан адрес
            </span>
          </div>
        </template>

        <template v-else>
          <div class="contacts">
            <div v-reveal class="contact">
              <div class="contact__icon"><AppIcon name="phone" /></div>
              <h3 class="contact__title">Телефон</h3>
              <p class="contact__text">
                {{ company.phone || "Укажите телефон" }}
              </p>
            </div>

            <div v-reveal="80" class="contact">
              <div class="contact__icon"><AppIcon name="pin" /></div>
              <h3 class="contact__title">Адрес</h3>
              <p class="contact__text">
                {{ company.address || "Укажите адрес производства и магазинов" }}
              </p>
            </div>

            <div v-reveal="160" class="contact">
              <div class="contact__icon"><AppIcon name="clock" /></div>
              <h3 class="contact__title">Часы работы</h3>
              <p class="contact__text">
                {{ company.hours || "Укажите часы работы" }}
              </p>
            </div>
          </div>

          <div v-reveal="120" class="map">
            <span class="map__pin"><AppIcon name="pin" /></span>
            <span class="map__title">Карта проезда</span>
            <span class="map__hint">
              Здесь появится карта, когда будет указан адрес
            </span>
          </div>
        </template>
      </div>
    </section>

    <section class="section section--cta">
      <div class="wrap">
        <div v-reveal class="cta-band">
          <div class="cta-band__text">
            <p class="eyebrow eyebrow--gold">Мясная деревня</p>
            <h2>Попробуйте продукцию собственного производства</h2>
            <p>
              Посмотрите меню кафе или найдите магазин, чтобы выбрать продукты
              на свой вкус.
            </p>
          </div>
          <div class="cta-band__actions">
            <a :href="cafeAppUrl" class="button button--gold">
              Меню кафе
            </a>
            <a href="#shops" class="button button--ghost">Магазины</a>
          </div>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { company } from "~/utils/company";
import {
  formatOpeningDate,
  formatWorkingHours,
  locationAllComingSoon,
  locationHasOpenUnit,
  locationMapUrl,
  unitTypeLabel,
} from "~/utils/locations";

useHead({
  link: [
    { rel: "preload", as: "image", href: "/hero.jpg", fetchpriority: "high" },
  ],
});

const config = useRuntimeConfig();
const cafeAppUrl = String(config.public.cafeAppUrl);
const { locations, pending } = useLocations();

const primaryLocation = computed(
  () =>
    locations.value.find((location) => locationHasOpenUnit(location)) ??
    locations.value[0] ??
    null,
);

const primaryLocationMapUrl = computed(() =>
  primaryLocation.value ? locationMapUrl(primaryLocation.value) : "",
);

const cafeFeatures = [
  { icon: "plate", title: "Блюда из нашей продукции" },
  { icon: "cup", title: "Уютная атмосфера" },
  { icon: "calendar", title: "Бронь стола" },
];

const shopFeatures = [
  { icon: "drop", title: "Свежая продукция каждый день" },
  { icon: "pin", title: "Удобное расположение" },
  { icon: "tag", title: "Приятные цены и акции" },
];

const directions = [
  {
    icon: "factory",
    title: "Производство",
    text: "Колбасные изделия, деликатесы и полуфабрикаты",
  },
  {
    icon: "bowl",
    title: "Кафе",
    text: "Мясные блюда из собственной продукции",
  },
  {
    icon: "store",
    title: "Магазины",
    text: "Свежие продукты каждый день",
  },
];
</script>
