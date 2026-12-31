<template>
  <PageContainer class="py-10 lg:py-16">
    <!-- Intro -->
    <section
      class="bg-brand-dark rounded-3xl px-8 py-12 lg:px-14 lg:py-16 flex flex-col gap-5"
    >
      <span
        class="text-brand-primary text-xs font-semibold uppercase tracking-widest"
        >Conócenos</span
      >
      <h1 class="text-white text-3xl lg:text-5xl font-bold leading-tight">
        Hola, esto es Domi.
      </h1>
      <div
        class="flex flex-col gap-4 max-w-2xl text-white/70 text-sm lg:text-base leading-relaxed"
      >
        <p>
          Domi es un side project. Nació porque quería cerrar los vacíos que
          tenía (y todavía tengo) sobre cómo un sistema real llega a producción.
        </p>
        <p>
          Quería entender system design, sus tradeoffs y cómo estirar un
          presupuesto corto,
          <strong class="text-white font-semibold">300 dólares</strong>, para
          atender a usuarios reales como tú :)
        </p>
      </div>
    </section>

    <!-- Por qué vivienda -->
    <section class="mt-16 flex flex-col gap-3">
      <span
        class="text-brand-muted text-xs font-semibold uppercase tracking-widest"
        >Por qué vivienda</span
      >
      <h2 class="text-brand-text text-2xl lg:text-3xl font-bold max-w-xl">
        Porque no es una decisión que se tome a la ligera.
      </h2>
      <p
        class="text-brand-muted text-sm lg:text-base max-w-2xl leading-relaxed"
      >
        En Colombia la vivienda es cara, hay pocas opciones y cada vez son más
        pequeñas. Encontrar la ideal es cada vez más difícil, y ahí puede irse
        buena parte de tu patrimonio. Por eso quiero poner a tu disposición dos
        herramientas.
      </p>

      <div class="mt-5 grid gap-4 md:grid-cols-2">
        <article
          class="bg-white border border-brand-border rounded-3xl p-8 flex flex-col items-start gap-3"
        >
          <h3 class="text-brand-text text-xl font-bold">
            Cuánto podría valer tu inmueble
          </h3>
          <p class="text-brand-muted text-sm leading-relaxed flex-1">
            Un modelo que entrené con unas 53.000 propiedades de Bogotá, con
            datos de 2024. Te da una luz sobre el precio, pero no reemplaza un
            avalúo oficial.
          </p>
          <BaseButton :to="{ name: 'avm' }" size="sm">
            Avalúa tu propiedad
          </BaseButton>
        </article>
        <article
          class="bg-white border border-brand-border rounded-3xl p-8 flex flex-col items-start gap-3"
        >
          <h3 class="text-brand-text text-xl font-bold">
            Qué te queda cerca de verdad
          </h3>
          <p class="text-brand-muted text-sm leading-relaxed flex-1">
            Isócronas hechas con OpenStreetMap, un mapa abierto que arma la
            comunidad. A veces tiene información desactualizada: úsalo como
            guía, no como una verdad infalible.
          </p>
          <BaseButton :to="{ name: 'feed-list' }" size="sm">
            Explora propiedades
          </BaseButton>
        </article>
      </div>
    </section>

    <!-- Isócronas -->
    <section class="mt-16 flex flex-col gap-3">
      <span
        class="text-brand-muted text-xs font-semibold uppercase tracking-widest"
        >¿Iso qué?</span
      >
      <h2 class="text-brand-text text-2xl lg:text-3xl font-bold">
        Qué es una isócrona
      </h2>
      <p
        class="text-brand-muted text-sm lg:text-base max-w-2xl leading-relaxed"
      >
        Es la zona a la que alcanzas a llegar desde un punto en cierto tiempo.
        Viene del griego: <em>isos</em>, igual, y <em>chronos</em>, tiempo. Todo
        lo que está en el borde te queda a los mismos minutos.
      </p>

      <div class="mt-5 grid gap-8 md:grid-cols-2">
        <figure class="flex flex-col gap-3">
          <img
            src="@/assets/isochrone-circle.svg"
            alt="Mapa con un círculo alrededor de una casa. El parque queda dentro del círculo, al otro lado de un canal."
            class="w-full h-auto"
          />
          <figcaption class="text-brand-muted text-sm leading-relaxed">
            <strong class="text-brand-text">Con un círculo</strong>, el parque
            parece cerca. Pero hay un canal en medio y tú no vuelas.
          </figcaption>
        </figure>
        <figure class="flex flex-col gap-3">
          <img
            src="@/assets/isochrone-streets.svg"
            alt="El mismo mapa con tres zonas que siguen las calles y cruzan el canal solo por el puente. El parque queda por fuera."
            class="w-full h-auto"
          />
          <figcaption class="text-brand-muted text-sm leading-relaxed">
            <strong class="text-brand-text">Con una isócrona</strong>, sigues
            las calles y cruzas por el puente. El parque queda a más de 15
            minutos.
          </figcaption>
          <ul
            class="flex flex-wrap gap-4 text-brand-text text-xs font-semibold"
          >
            <li
              v-for="minutes in ISOCHRONE_MINUTES"
              :key="minutes"
              class="flex items-center gap-2"
            >
              <span
                class="w-3 h-3 rounded-full"
                :style="{ backgroundColor: ISOCHRONE_COLORS[minutes] }"
              />
              {{ minutes }} min
            </li>
          </ul>
        </figure>
      </div>

      <p
        class="mt-5 text-brand-muted text-sm lg:text-base max-w-2xl leading-relaxed"
      >
        En Domi las ves en la página de cada propiedad, a 5, 10 y 15 minutos a
        pie, en bici o en carro. En carro no cuentan los trancones, así que en
        hora pico réstale optimismo.
      </p>
    </section>
  </PageContainer>
</template>

<script lang="ts" setup>
import BaseButton from "@/components/shared/BaseButton.vue";
import PageContainer from "@/components/shared/PageContainer.vue";
import { ISOCHRONE_COLORS } from "@/constants/poiColors";

const ISOCHRONE_MINUTES = [5, 10, 15];
</script>
