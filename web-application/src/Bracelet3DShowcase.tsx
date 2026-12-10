import React, { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import gsap from 'gsap';
import { type Language } from './translations';

interface PartInfo {
  id: string;
  num: string;
  shortName: string;
  overline: string;
  title: string;
  subtitle: string;
  description: string;
  specs: { label: string; value: string }[];
  pins: { title: string; sub: string }[];
  color: string;
}

const contentByLang: Record<
  Language,
  {
    headerTag: string;
    headerTitle: string;
    dragHint: string;
    xrayLabel: string;
    parts: PartInfo[];
  }
> = {
  ru: {
    headerTag: 'ИНЖЕНЕРНАЯ АРХИТЕКТУРА SUGUARD',
    headerTitle: 'Создан для точности.',
    dragHint: 'Зажмите мышь для вращения 360°',
    xrayLabel: 'Показать все слои (Рентген)',
    parts: [
      {
        id: 'assembled',
        num: '01',
        shortName: 'Смарт-браслет',
        overline: 'НОВЫЙ КОРПУС • LOW-POLY ДИЗАЙН',
        title: 'Смарт-браслет SuGuard',
        subtitle: 'Квадратный корпус с гранёным рельефом и силиконовый ремешок',
        description:
          'Новый корпус SuGuard — компактный квадрат с гранёной low-poly поверхностью. Вся электроника спрятана внутри: на нижней стороне — окно оптического датчика, обращённое к коже, на боковой грани — разъём USB-C и доступ к кнопкам RESET и BOOT. Мягкий силиконовый ремешок с застёжкой pin-and-tuck держит датчик прижатым к запястью.',
        specs: [
          { label: 'Дизайн', value: 'Low-poly' },
          { label: 'Зарядка', value: 'USB-C' },
          { label: 'Ремешок', value: 'Силикон' },
        ],
        pins: [
          { title: 'Корпус из двух частей', sub: 'Гранёная крышка + нижняя панель с окном датчика' },
          { title: 'Боковая грань', sub: 'Разъём USB-C и кнопки RESET / BOOT' },
          { title: 'Ремешок pin-and-tuck', sub: 'Мягкий силикон, регулировка по отверстиям' },
        ],
        color: '#00d4aa',
      },
      {
        id: 'stack',
        num: '02',
        shortName: 'Взрыв-схема',
        overline: 'ВНУТРЕННЯЯ КОМПОНОВКА • 5 СЛОЁВ',
        title: 'Что внутри SuGuard',
        subtitle: 'Пять слоёв от гранёной крышки до окна датчика',
        description:
          'Под гранёной крышкой лежит Li-Po аккумулятор 502030, под ним — плата SuGuard.Health с модулем ESP32-C3. Под платой стоит модуль MAX30102: его светодиоды и фотоприёмник смотрят в окно нижней панели, прямо на кожу запястья.',
        specs: [
          { label: 'Слоёв', value: '5' },
          { label: 'Окно датчика', value: 'К коже' },
          { label: 'Корпус', value: '2 части' },
        ],
        pins: [
          { title: 'Гранёная крышка', sub: 'Корпус с вырезами под USB-C и кнопки' },
          { title: 'Электроника', sub: 'Аккумулятор + плата + MAX30102' },
          { title: 'Нижняя панель', sub: 'Окно датчика к запястью' },
        ],
        color: '#38bdf8',
      },
      {
        id: 'battery',
        num: '03',
        shortName: 'Аккумулятор',
        overline: 'ПИТАНИЕ • LI-PO 502030',
        title: 'Li-Po аккумулятор 502030',
        subtitle: '3.7 В, 200 мА·ч, со встроенной платой защиты',
        description:
          'Плоская литий-полимерная ячейка 5 × 20 × 30 мм в алюминиевой ламинированной оболочке. Под янтарной каптоновой лентой — плата защиты от переразряда, перезаряда и короткого замыкания. Аккумулятор заряжается через USB-C контроллером TP4056 на основной плате; светодиоды CHRG и STDBY показывают зарядку и полный заряд.',
        specs: [
          { label: 'Ёмкость', value: '200 мА·ч' },
          { label: 'Напряжение', value: '3.7 В' },
          { label: 'Энергия', value: '0.74 Вт·ч' },
        ],
        pins: [
          { title: 'Ячейка 502030', sub: '5 × 20 × 30 мм, литий-полимер' },
          { title: 'Плата защиты + каптон', sub: 'От переразряда, перезаряда и КЗ' },
          { title: 'Провода питания', sub: 'К площадкам VDD / GND на плате' },
        ],
        color: '#facc15',
      },
      {
        id: 'pcb',
        num: '04',
        shortName: 'Плата PCB',
        overline: 'ОСНОВНАЯ ПЛАТА • SUGUARD.HEALTH',
        title: 'Плата SuGuard.Health',
        subtitle: 'ESP32-C3, зарядка по USB-C, питание и кнопки на одной плате',
        description:
          'Зелёная плата SuGuard.Health собрана вокруг модуля Espressif ESP32-C3-WROOM-02 (RISC-V, Wi-Fi и Bluetooth LE 5), антенна которого вынесена за край платы. Ниже — контроллер заряда TP4056, стабилизатор 3.3 В AP2112K, защита USB от статики USBLC6, разъём USB-C с кнопками RESET (S1) и BOOT (S2) по бокам и выключатель питания на краю платы.',
        specs: [
          { label: 'Микроконтроллер', value: 'ESP32-C3' },
          { label: 'Связь', value: 'Wi-Fi + BLE 5' },
          { label: 'Разъём', value: 'USB-C' },
        ],
        pins: [
          { title: 'ESP32-C3-WROOM-02', sub: 'RISC-V 160 МГц, 4 МБ флеш, антенна на модуле' },
          { title: 'TP4056 + AP2112K + USBLC6', sub: 'Зарядка, питание 3.3 В, защита USB' },
          { title: 'USB-C, RESET / BOOT, выключатель', sub: 'Зарядка, прошивка и консоль' },
        ],
        color: '#22c55e',
      },
      {
        id: 'sensor',
        num: '05',
        shortName: 'MAX30102',
        overline: 'ОПТИЧЕСКИЙ ДАТЧИК • PPG',
        title: 'Оптический датчик MAX30102',
        subtitle: 'Пульс и SpO2 по свету, без прокола кожи',
        description:
          'Модуль MAX30102 смотрит в окно на нижней стороне корпуса. Он подсвечивает кожу красным (660 нм) и инфракрасным (880 нм) светом, а фотоприёмник с 18-битным АЦП измеряет, сколько света возвращается обратно. Из этого сигнала прошивка с нейросетевым фильтром помех от движения вычисляет пульс и сатурацию кислорода (SpO2).',
        specs: [
          { label: 'Длины волн', value: '660 / 880 нм' },
          { label: 'АЦП', value: '18 бит' },
          { label: 'Интерфейс', value: 'I²C' },
        ],
        pins: [
          { title: 'Светодиоды 660 / 880 нм', sub: 'Красный и инфракрасный' },
          { title: 'Фотоприёмник', sub: '18-битный АЦП с подавлением засветки' },
          { title: 'Контакты VIN, SDA, SCL, INT', sub: 'Подключение к основной плате' },
        ],
        color: '#f43f5e',
      },
    ],
  },
  en: {
    headerTag: 'SUGUARD HARDWARE ENGINEERING',
    headerTitle: 'Engineered for precision.',
    dragHint: 'Drag to rotate 360°',
    xrayLabel: 'Show All Layers (X-Ray)',
    parts: [
      {
        id: 'assembled',
        num: '01',
        shortName: 'Wearable',
        overline: 'NEW ENCLOSURE • LOW-POLY DESIGN',
        title: 'SuGuard Smart Band',
        subtitle: 'Square faceted enclosure on a soft silicone strap',
        description:
          'The new SuGuard enclosure is a compact square with a faceted low-poly surface. All electronics sit inside: the optical sensor window on the underside faces the skin, and the side face carries the USB-C port and access to the RESET and BOOT buttons. A soft silicone pin-and-tuck strap keeps the sensor pressed against the wrist.',
        specs: [
          { label: 'Design', value: 'Low-poly' },
          { label: 'Charging', value: 'USB-C' },
          { label: 'Strap', value: 'Silicone' },
        ],
        pins: [
          { title: 'Two-part enclosure', sub: 'Faceted cover + base plate with sensor window' },
          { title: 'Side face', sub: 'USB-C port plus RESET / BOOT buttons' },
          { title: 'Pin-and-tuck strap', sub: 'Soft silicone, hole-adjustable fit' },
        ],
        color: '#00d4aa',
      },
      {
        id: 'stack',
        num: '02',
        shortName: 'Exploded View',
        overline: 'INTERNAL LAYOUT • 5 LAYERS',
        title: 'Inside SuGuard',
        subtitle: 'Five layers from the faceted cover to the sensor window',
        description:
          'Under the faceted cover sits a 502030 Li-Po cell, and below it the SuGuard.Health board with its ESP32-C3 module. The MAX30102 module sits under the board: its LEDs and photodetector look through the window in the base plate straight at the skin.',
        specs: [
          { label: 'Layers', value: '5' },
          { label: 'Sensor Window', value: 'Skin-facing' },
          { label: 'Enclosure', value: '2 parts' },
        ],
        pins: [
          { title: 'Faceted Cover', sub: 'Body with cut-outs for USB-C and buttons' },
          { title: 'Electronics', sub: 'Battery + PCB + MAX30102' },
          { title: 'Base Plate', sub: 'Sensor window facing the wrist' },
        ],
        color: '#38bdf8',
      },
      {
        id: 'battery',
        num: '03',
        shortName: 'Battery',
        overline: 'POWER • LI-PO 502030',
        title: '502030 Li-Po Cell',
        subtitle: '3.7 V, 200 mAh with a built-in protection board',
        description:
          'A flat 5 × 20 × 30 mm lithium-polymer cell in an aluminium laminate pouch. Under the amber Kapton tape sits a protection board against over-discharge, overcharge and short circuits. The cell charges over USB-C through the TP4056 charger on the main board; the CHRG and STDBY LEDs show charging and a full battery.',
        specs: [
          { label: 'Capacity', value: '200 mAh' },
          { label: 'Voltage', value: '3.7 V' },
          { label: 'Energy', value: '0.74 Wh' },
        ],
        pins: [
          { title: '502030 Cell', sub: '5 × 20 × 30 mm lithium-polymer' },
          { title: 'Protection Board + Kapton', sub: 'Over-discharge, overcharge, short circuit' },
          { title: 'Power Leads', sub: 'To the VDD / GND pads on the board' },
        ],
        color: '#facc15',
      },
      {
        id: 'pcb',
        num: '04',
        shortName: 'Main PCB',
        overline: 'MAIN BOARD • SUGUARD.HEALTH',
        title: 'SuGuard.Health PCB',
        subtitle: 'ESP32-C3, USB-C charging, power and buttons on one board',
        description:
          'The green SuGuard.Health board is built around an Espressif ESP32-C3-WROOM-02 module (RISC-V, Wi-Fi and Bluetooth LE 5) whose antenna extends past the board edge. Below it sit the TP4056 charger, the AP2112K 3.3 V regulator, USBLC6 ESD protection, the USB-C port flanked by the RESET (S1) and BOOT (S2) buttons, and a power switch on the board edge.',
        specs: [
          { label: 'MCU', value: 'ESP32-C3' },
          { label: 'Wireless', value: 'Wi-Fi + BLE 5' },
          { label: 'Port', value: 'USB-C' },
        ],
        pins: [
          { title: 'ESP32-C3-WROOM-02', sub: 'RISC-V 160 MHz, 4 MB flash, on-module antenna' },
          { title: 'TP4056 + AP2112K + USBLC6', sub: 'Charging, 3.3 V supply, USB protection' },
          { title: 'USB-C, RESET / BOOT, power switch', sub: 'Charging, flashing and console' },
        ],
        color: '#22c55e',
      },
      {
        id: 'sensor',
        num: '05',
        shortName: 'MAX30102',
        overline: 'OPTICAL SENSOR • PPG',
        title: 'MAX30102 Optical Sensor',
        subtitle: 'Pulse and SpO2 from light, no needles',
        description:
          'The MAX30102 module looks through the window on the underside of the enclosure. It lights the skin with red (660 nm) and infrared (880 nm) LEDs while a photodetector with an 18-bit ADC measures how much light comes back. From that signal the firmware, with its neural motion-artefact filter, computes pulse and blood-oxygen saturation (SpO2).',
        specs: [
          { label: 'Wavelengths', value: '660 / 880 nm' },
          { label: 'ADC', value: '18-bit' },
          { label: 'Interface', value: 'I²C' },
        ],
        pins: [
          { title: '660 / 880 nm LEDs', sub: 'Red and infrared' },
          { title: 'Photodetector', sub: '18-bit ADC with ambient-light rejection' },
          { title: 'VIN, SDA, SCL, INT pads', sub: 'Link to the main board' },
        ],
        color: '#f43f5e',
      },
    ],
  },
  kk: {
    headerTag: 'SUGUARD ИНЖЕНЕРЛІК АРХИТЕКТУРАСЫ',
    headerTitle: 'Дәлдік үшін жасалған.',
    dragHint: '360° айналдыру үшін тінтуірді басыңыз',
    xrayLabel: 'Барлық қабаттар (Рентген)',
    parts: [
      {
        id: 'assembled',
        num: '01',
        shortName: 'Білезік',
        overline: 'ЖАҢА КОРПУС • LOW-POLY ДИЗАЙН',
        title: 'SuGuard смарт-білезігі',
        subtitle: 'Қырлы бедері бар шаршы корпус және жұмсақ силикон бау',
        description:
          'SuGuard-тың жаңа корпусы — қырлы low-poly беті бар ықшам шаршы. Барлық электроника ішінде: төменгі жағында теріге қараған оптикалық датчик терезесі, бүйір қырында USB-C порты және RESET пен BOOT түймелеріне қол жеткізу бар. Pin-and-tuck бекіткіші бар жұмсақ силикон бау датчикті білекке тығыз басып тұрады.',
        specs: [
          { label: 'Дизайн', value: 'Low-poly' },
          { label: 'Қуаттау', value: 'USB-C' },
          { label: 'Бау', value: 'Силикон' },
        ],
        pins: [
          { title: 'Екі бөлікті корпус', sub: 'Қырлы қақпақ + датчик терезесі бар төменгі панель' },
          { title: 'Бүйір қыры', sub: 'USB-C порты және RESET / BOOT түймелері' },
          { title: 'Pin-and-tuck бауы', sub: 'Жұмсақ силикон, тесіктер арқылы реттеледі' },
        ],
        color: '#00d4aa',
      },
      {
        id: 'stack',
        num: '02',
        shortName: 'Жарылыс-схема',
        overline: 'ІШКІ ҚҰРЫЛЫМ • 5 ҚАБАТ',
        title: 'SuGuard ішінде не бар',
        subtitle: 'Қырлы қақпақтан датчик терезесіне дейін бес қабат',
        description:
          'Қырлы қақпақтың астында 502030 Li-Po аккумуляторы, оның астында ESP32-C3 модулі бар SuGuard.Health платасы орналасқан. Платаның астында MAX30102 модулі тұр: оның жарық диодтары мен фотоқабылдағышы төменгі панельдегі терезе арқылы тікелей теріге қарайды.',
        specs: [
          { label: 'Қабат', value: '5' },
          { label: 'Датчик терезесі', value: 'Теріге' },
          { label: 'Корпус', value: '2 бөлік' },
        ],
        pins: [
          { title: 'Қырлы қақпақ', sub: 'USB-C мен түймелерге арналған ойықтары бар корпус' },
          { title: 'Электроника', sub: 'Аккумулятор + плата + MAX30102' },
          { title: 'Төменгі панель', sub: 'Білекке қараған датчик терезесі' },
        ],
        color: '#38bdf8',
      },
      {
        id: 'battery',
        num: '03',
        shortName: 'Аккумулятор',
        overline: 'ҚУАТ • LI-PO 502030',
        title: '502030 Li-Po аккумуляторы',
        subtitle: '3.7 В, 200 мА·сағ, кірістірілген қорғау платасымен',
        description:
          'Алюминий ламинатты қабықтағы 5 × 20 × 30 мм жалпақ литий-полимер ұяшығы. Янтарь түсті каптон таспасының астында шамадан тыс разрядтан, асыра зарядтан және қысқа тұйықталудан қорғайтын плата бар. Аккумулятор негізгі платадағы TP4056 контроллері арқылы USB-C-ден зарядталады; CHRG және STDBY жарық диодтары зарядталуды және толық зарядты көрсетеді.',
        specs: [
          { label: 'Сыйымдылығы', value: '200 мА·сағ' },
          { label: 'Кернеу', value: '3.7 В' },
          { label: 'Энергия', value: '0.74 Вт·сағ' },
        ],
        pins: [
          { title: '502030 ұяшығы', sub: '5 × 20 × 30 мм, литий-полимер' },
          { title: 'Қорғау платасы + каптон', sub: 'Разрядтан, асыра зарядтан және ҚТ-дан' },
          { title: 'Қуат сымдары', sub: 'Платадағы VDD / GND алаңдарына' },
        ],
        color: '#facc15',
      },
      {
        id: 'pcb',
        num: '04',
        shortName: 'PCB платасы',
        overline: 'НЕГІЗГІ ПЛАТА • SUGUARD.HEALTH',
        title: 'SuGuard.Health платасы',
        subtitle: 'ESP32-C3, USB-C арқылы зарядтау, қуат және түймелер бір платада',
        description:
          'Жасыл SuGuard.Health платасы Espressif ESP32-C3-WROOM-02 модулінің (RISC-V, Wi-Fi және Bluetooth LE 5) айналасында жиналған, модуль антеннасы плата шетінен шығып тұрады. Төменде TP4056 зарядтау контроллері, AP2112K 3.3 В тұрақтандырғышы, USBLC6 статикадан қорғауы, екі жағында RESET (S1) және BOOT (S2) түймелері бар USB-C порты және плата шетіндегі қуат ажыратқышы орналасқан.',
        specs: [
          { label: 'Микроконтроллер', value: 'ESP32-C3' },
          { label: 'Байланыс', value: 'Wi-Fi + BLE 5' },
          { label: 'Порт', value: 'USB-C' },
        ],
        pins: [
          { title: 'ESP32-C3-WROOM-02', sub: 'RISC-V 160 МГц, 4 МБ флеш, модульдегі антенна' },
          { title: 'TP4056 + AP2112K + USBLC6', sub: 'Зарядтау, 3.3 В қуат, USB қорғауы' },
          { title: 'USB-C, RESET / BOOT, ажыратқыш', sub: 'Зарядтау, микробағдарлама жүктеу және консоль' },
        ],
        color: '#22c55e',
      },
      {
        id: 'sensor',
        num: '05',
        shortName: 'MAX30102',
        overline: 'ОПТИКАЛЫҚ ДАТЧИК • PPG',
        title: 'MAX30102 оптикалық датчигі',
        subtitle: 'Тамыр соғысы мен SpO2 жарық арқылы, теріні теспей',
        description:
          'MAX30102 модулі корпустың төменгі жағындағы терезеге қарайды. Ол теріні қызыл (660 нм) және инфрақызыл (880 нм) жарықпен жарықтандырады, ал 18-биттік АЦТ-сы бар фотоқабылдағыш кері қайтқан жарық мөлшерін өлшейді. Осы сигналдан микробағдарлама қозғалыс кедергілерін нейрожелілік сүзгімен тазартып, тамыр соғысын және қанның оттегімен қанығуын (SpO2) есептейді.',
        specs: [
          { label: 'Толқын ұзындығы', value: '660 / 880 нм' },
          { label: 'АЦТ', value: '18 бит' },
          { label: 'Интерфейс', value: 'I²C' },
        ],
        pins: [
          { title: '660 / 880 нм жарық диодтары', sub: 'Қызыл және инфрақызыл' },
          { title: 'Фотоқабылдағыш', sub: 'Сыртқы жарықты басатын 18-биттік АЦТ' },
          { title: 'VIN, SDA, SCL, INT алаңдары', sub: 'Негізгі платаға қосылу' },
        ],
        color: '#f43f5e',
      },
    ],
  },
};

/* -------------------------------------------------------------------------- */
/* Dimensions (millimetres, measured from the photos of the new hardware)     */
/* -------------------------------------------------------------------------- */

/** Scene units per millimetre (1 unit = 12.5 mm). */
const MM = 0.08;
const u = (mm: number) => mm * MM;

/**
 * Case coordinates: origin in the middle of the case, +y up (away from the wrist),
 * +z towards the side face with the USB-C port, the strap runs along ±x.
 * The enclosure has two parts: a cover (faceted roof + walls) and a base plate
 * with the sensor window.
 */
const CASE = {
  size: 42,
  radius: 3,
  wall: 2,
  baseBottom: -6.9,
  baseTop: -5.4,
  slotTop: 0.4,
  notchTop: 2.6,
  roofBottom: 6.6,
  roofTop: 8.1,
};

/**
 * The side face with the ports: a long slot just above the base plate that exposes
 * the board edge with S1 (RESET) and S2 (BOOT), and a taller notch for the USB-C plug.
 */
const PORT_SLOT: [number, number] = [-12, 12];
const USB_NOTCH: [number, number] = [-4.4, 4.4];

/** Main board, about 26.5 × 32 mm; board z grows towards the USB-C edge. */
const BOARD = { w: 26.5, d: 32, t: 1.0, y: -2.5, z: 3.0 };
/** MH-ET LIVE MAX30102 breakout, resting on the base plate over the window. */
const SENSOR = { w: 18, d: 16, t: 0.8, y: -5.0 };
const WINDOW = { w: 16, d: 14.4, r: 1.2 };
/** 502030 Li-Po: 5 × 20 × 30 mm including the protection board under Kapton. */
const BATTERY = { w: 20, t: 5, l: 30, y: 3.95, z: -0.5 };
const BASE_CENTER_Y = (CASE.baseBottom + CASE.baseTop) / 2;

/* -------------------------------------------------------------------------- */
/* Geometry helpers                                                            */
/* -------------------------------------------------------------------------- */

function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function sampleKeyframes(values: number[], tNorm: number): number {
  const n = values.length - 1;
  const scaled = THREE.MathUtils.clamp(tNorm, 0, 1) * n;
  const idx = Math.min(Math.floor(scaled), n - 1);
  const frac = scaled - idx;
  const smooth = frac * frac * (3 - 2 * frac);
  return THREE.MathUtils.lerp(values[idx], values[idx + 1], smooth);
}

/** Adds a rounded rectangle (scene units) to a path; shape y is -z in the scene. */
function roundedRectPath(path: THREE.Path, w: number, d: number, r: number, cx = 0, cy = 0): void {
  const x0 = cx - w / 2;
  const x1 = cx + w / 2;
  const y0 = cy - d / 2;
  const y1 = cy + d / 2;
  const rr = Math.max(0.0001, Math.min(r, w / 2, d / 2));
  path.moveTo(x0 + rr, y0);
  path.lineTo(x1 - rr, y0);
  path.absarc(x1 - rr, y0 + rr, rr, -Math.PI / 2, 0, false);
  path.lineTo(x1, y1 - rr);
  path.absarc(x1 - rr, y1 - rr, rr, 0, Math.PI / 2, false);
  path.lineTo(x0 + rr, y1);
  path.absarc(x0 + rr, y1 - rr, rr, Math.PI / 2, Math.PI, false);
  path.lineTo(x0, y0 + rr);
  path.absarc(x0 + rr, y0 + rr, rr, Math.PI, Math.PI * 1.5, false);
}

/** Extrudes a shape drawn in the XZ plane upwards, from y = 0 to y = height (units). */
function extrudeUp(shape: THREE.Shape, height: number, bevel = 0): THREE.ExtrudeGeometry {
  const geo = new THREE.ExtrudeGeometry(shape, {
    depth: Math.max(0.0001, height - 2 * bevel),
    bevelEnabled: bevel > 0,
    bevelSize: bevel,
    bevelThickness: bevel,
    bevelSegments: 3,
    curveSegments: 10,
    steps: 1,
  });
  geo.rotateX(-Math.PI / 2);
  geo.translate(0, bevel, 0);
  return geo;
}

/** Rounded plate lying in XZ from y = 0 to `thickness` (all sizes in mm). */
function roundedPlate(
  w: number,
  d: number,
  thickness: number,
  r: number,
  bevel = 0,
  holes: { w: number; d: number; r: number; x?: number; z?: number }[] = []
): THREE.ExtrudeGeometry {
  const shape = new THREE.Shape();
  roundedRectPath(shape, u(w - 2 * bevel), u(d - 2 * bevel), u(Math.max(0.2, r - bevel)));
  holes.forEach((h) => {
    const hole = new THREE.Path();
    roundedRectPath(hole, u(h.w + 2 * bevel), u(h.d + 2 * bevel), u(h.r + bevel), u(h.x ?? 0), -u(h.z ?? 0));
    shape.holes.push(hole);
  });
  return extrudeUp(shape, u(thickness), u(bevel));
}

/**
 * One horizontal band of the case wall between y0 and y1 (mm). `gaps` are x ranges
 * cut through the front wall; the band then comes back as a C shape plus pillars.
 */
function wallBand(y0: number, y1: number, gaps: [number, number][] = []): THREE.BufferGeometry[] {
  const half = u(CASE.size / 2);
  const r = u(CASE.radius);
  const ih = half - u(CASE.wall);
  const ir = Math.max(u(0.6), r - u(CASE.wall));
  const height = u(y1 - y0);
  const place = (geo: THREE.BufferGeometry) => geo.translate(0, u(y0), 0);

  if (gaps.length === 0) {
    const ring = new THREE.Shape();
    roundedRectPath(ring, half * 2, half * 2, r);
    const hole = new THREE.Path();
    roundedRectPath(hole, ih * 2, ih * 2, ir);
    ring.holes.push(hole);
    return [place(extrudeUp(ring, height))];
  }

  // The front wall (scene z = +half) is the bottom edge of the shape (shape y = -half).
  const sorted = [...gaps].sort((a, b) => a[0] - b[0]).map(([a, b]) => [u(a), u(b)] as const);
  const firstLeft = sorted[0][0];
  const lastRight = sorted[sorted.length - 1][1];

  const c = new THREE.Shape();
  c.moveTo(firstLeft, -half);
  c.lineTo(-half + r, -half);
  c.absarc(-half + r, -half + r, r, -Math.PI / 2, -Math.PI, true);
  c.lineTo(-half, half - r);
  c.absarc(-half + r, half - r, r, Math.PI, Math.PI / 2, true);
  c.lineTo(half - r, half);
  c.absarc(half - r, half - r, r, Math.PI / 2, 0, true);
  c.lineTo(half, -half + r);
  c.absarc(half - r, -half + r, r, 0, -Math.PI / 2, true);
  c.lineTo(lastRight, -half);
  c.lineTo(lastRight, -ih);
  c.lineTo(ih - ir, -ih);
  c.absarc(ih - ir, -ih + ir, ir, -Math.PI / 2, 0, false);
  c.lineTo(ih, ih - ir);
  c.absarc(ih - ir, ih - ir, ir, 0, Math.PI / 2, false);
  c.lineTo(-ih + ir, ih);
  c.absarc(-ih + ir, ih - ir, ir, Math.PI / 2, Math.PI, false);
  c.lineTo(-ih, -ih + ir);
  c.absarc(-ih + ir, -ih + ir, ir, Math.PI, Math.PI * 1.5, false);
  c.lineTo(firstLeft, -ih);
  c.lineTo(firstLeft, -half);

  const out: THREE.BufferGeometry[] = [place(extrudeUp(c, height))];
  for (let i = 0; i < sorted.length - 1; i++) {
    const x0 = sorted[i][1];
    const x1 = sorted[i + 1][0];
    const pillar = new THREE.Shape();
    pillar.moveTo(x0, -half);
    pillar.lineTo(x1, -half);
    pillar.lineTo(x1, -ih);
    pillar.lineTo(x0, -ih);
    pillar.lineTo(x0, -half);
    out.push(place(extrudeUp(pillar, height)));
  }
  return out;
}

/** Moves a point on the corner of a square onto the arc of the rounded square. */
function onRoundedSquare(x: number, z: number, half: number, r: number): [number, number] {
  const inner = half - r;
  if (Math.abs(x) > inner && Math.abs(z) > inner) {
    const sx = Math.sign(x);
    const sz = Math.sign(z);
    const dx = x - sx * inner;
    const dz = z - sz * inner;
    const len = Math.hypot(dx, dz) || 1;
    return [sx * inner + (dx / len) * r, sz * inner + (dz / len) * r];
  }
  return [x, z];
}

/**
 * Low-poly faceted relief over a rounded square (units). The rim stays at y = 0 so it
 * meets the roof plate; inner vertices are jittered and raised up to `maxH`.
 */
function createFacetedSurface(
  size: number,
  radius: number,
  divisions: number,
  maxH: number,
  seed: number
): THREE.BufferGeometry {
  const rand = mulberry32(seed);
  const half = size / 2;
  const step = size / divisions;
  const grid: THREE.Vector3[][] = [];
  for (let i = 0; i <= divisions; i++) {
    const row: THREE.Vector3[] = [];
    for (let j = 0; j <= divisions; j++) {
      let x = -half + j * step;
      let z = -half + i * step;
      let y = 0;
      const rim = Math.min(i, j, divisions - i, divisions - j);
      if (rim === 0) {
        [x, z] = onRoundedSquare(x, z, half, radius);
      } else {
        x += (rand() - 0.5) * step * 0.7;
        z += (rand() - 0.5) * step * 0.7;
        y = maxH * (0.25 + 0.75 * rand()) * (rim === 1 ? 0.5 : 1);
      }
      row.push(new THREE.Vector3(x, y, z));
    }
    grid.push(row);
  }

  const pos: number[] = [];
  const tri = (a: THREE.Vector3, b: THREE.Vector3, c: THREE.Vector3) =>
    pos.push(a.x, a.y, a.z, b.x, b.y, b.z, c.x, c.y, c.z);
  for (let i = 0; i < divisions; i++) {
    for (let j = 0; j < divisions; j++) {
      const a = grid[i][j];
      const b = grid[i][j + 1];
      const c = grid[i + 1][j];
      const d = grid[i + 1][j + 1];
      if (rand() < 0.5) {
        tri(a, c, b);
        tri(b, c, d);
      } else {
        tri(a, c, d);
        tri(a, d, b);
      }
    }
  }
  const uv: number[] = [];
  for (let k = 0; k < pos.length; k += 3) uv.push(pos[k] / size + 0.5, 0.5 - pos[k + 2] / size);

  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  geo.computeVertexNormals();
  return geo;
}

/**
 * A strap band following a 2D profile in the XY plane (units), `width` across z.
 * Built by hand so the silicone bends smoothly around the wrist.
 */
function createStrapRibbon(
  control: THREE.Vector2[],
  width: number,
  thickness: number,
  segments = 72
): { geometry: THREE.BufferGeometry; curve: THREE.SplineCurve } {
  const curve = new THREE.SplineCurve(control);
  const pts = curve.getSpacedPoints(segments);
  const n = pts.length;
  const normals = pts.map((_, i) => {
    const a = pts[Math.max(0, i - 1)];
    const b = pts[Math.min(n - 1, i + 1)];
    const t = new THREE.Vector2().subVectors(b, a).normalize();
    return new THREE.Vector2(-t.y, t.x);
  });
  const hw = width / 2;
  const ht = thickness / 2;
  const P: number[] = [];
  const N: number[] = [];
  type V3 = [number, number, number];
  const outer = (i: number, z: number): V3 => [pts[i].x + normals[i].x * ht, pts[i].y + normals[i].y * ht, z];
  const inner = (i: number, z: number): V3 => [pts[i].x - normals[i].x * ht, pts[i].y - normals[i].y * ht, z];
  const quad = (p: V3[], nrm: V3[]) => {
    [0, 1, 2, 0, 2, 3].forEach((k) => {
      P.push(...p[k]);
      N.push(...nrm[k]);
    });
  };
  const zp: V3 = [0, 0, 1];
  const zm: V3 = [0, 0, -1];
  for (let i = 0; i < n - 1; i++) {
    const n0: V3 = [normals[i].x, normals[i].y, 0];
    const n1: V3 = [normals[i + 1].x, normals[i + 1].y, 0];
    const m0: V3 = [-n0[0], -n0[1], 0];
    const m1: V3 = [-n1[0], -n1[1], 0];
    quad([outer(i, -hw), outer(i, hw), outer(i + 1, hw), outer(i + 1, -hw)], [n0, n0, n1, n1]);
    quad([inner(i, hw), inner(i, -hw), inner(i + 1, -hw), inner(i + 1, hw)], [m0, m0, m1, m1]);
    quad([outer(i, hw), inner(i, hw), inner(i + 1, hw), outer(i + 1, hw)], [zp, zp, zp, zp]);
    quad([inner(i, -hw), outer(i, -hw), outer(i + 1, -hw), inner(i + 1, -hw)], [zm, zm, zm, zm]);
  }
  const t0 = new THREE.Vector2().subVectors(pts[1], pts[0]).normalize();
  const t1 = new THREE.Vector2().subVectors(pts[n - 1], pts[n - 2]).normalize();
  const b0: V3 = [-t0.x, -t0.y, 0];
  const b1: V3 = [t1.x, t1.y, 0];
  quad([outer(0, -hw), inner(0, -hw), inner(0, hw), outer(0, hw)], [b0, b0, b0, b0]);
  quad([outer(n - 1, hw), inner(n - 1, hw), inner(n - 1, -hw), outer(n - 1, -hw)], [b1, b1, b1, b1]);

  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(P, 3));
  geometry.setAttribute('normal', new THREE.Float32BufferAttribute(N, 3));
  return { geometry, curve };
}

/** Two-terminal SMD part (resistor, capacitor, LED), sizes in mm, sitting on y = 0. */
function createSMDPart(
  length: number,
  width: number,
  height: number,
  bodyMat: THREE.Material,
  termMat: THREE.Material
): THREE.Group {
  const g = new THREE.Group();
  const term = length * 0.22;
  const body = new THREE.Mesh(
    new THREE.BoxGeometry(u(length - 2 * term), u(height * 0.96), u(width * 0.96)),
    bodyMat
  );
  body.position.y = u(height / 2);
  const termGeo = new THREE.BoxGeometry(u(term), u(height), u(width));
  const left = new THREE.Mesh(termGeo, termMat);
  left.position.set(-u(length / 2 - term / 2), u(height / 2), 0);
  const right = new THREE.Mesh(termGeo, termMat);
  right.position.set(u(length / 2 - term / 2), u(height / 2), 0);
  g.add(body, left, right);
  return g;
}

/** Gull-wing IC (SOT-23, ESOP-8 …): body w × d × h mm, pins leave along ±z. */
function createIC(
  w: number,
  d: number,
  h: number,
  pinsFront: number,
  pinsBack: number,
  bodyMat: THREE.Material,
  pinMat: THREE.Material,
  dotMat: THREE.Material
): THREE.Group {
  const g = new THREE.Group();
  const body = new THREE.Mesh(new THREE.BoxGeometry(u(w), u(h), u(d)), bodyMat);
  body.position.y = u(h / 2 + 0.1);
  g.add(body);
  const dot = new THREE.Mesh(new THREE.CylinderGeometry(u(0.28), u(0.28), u(0.04), 14), dotMat);
  dot.position.set(-u(w / 2 - 0.6), u(h + 0.12), u(d / 2 - 0.6));
  g.add(dot);
  const pinGeo = new THREE.BoxGeometry(u(0.42), u(0.22), u(1.0));
  const addPins = (count: number, side: number) => {
    for (let i = 0; i < count; i++) {
      const x = count === 1 ? 0 : -w * 0.36 + (i / (count - 1)) * w * 0.72;
      const pin = new THREE.Mesh(pinGeo, pinMat);
      pin.position.set(u(x), u(0.15), side * u(d / 2 + 0.35));
      g.add(pin);
    }
  };
  addPins(pinsFront, 1);
  addPins(pinsBack, -1);
  return g;
}

/** Bakes every single-material mesh of a group into one mesh per material. */
function mergeStaticMeshes(group: THREE.Object3D): void {
  group.updateMatrixWorld(true);
  const toLocal = new THREE.Matrix4().copy(group.matrixWorld).invert();
  const buckets = new Map<
    THREE.Material,
    { geos: THREE.BufferGeometry[]; cast: boolean; receive: boolean; order: number }
  >();
  const sources: THREE.Mesh[] = [];
  group.traverse((obj) => {
    const mesh = obj as THREE.Mesh;
    if (!mesh.isMesh || Array.isArray(mesh.material) || mesh === group) return;
    const geo = mesh.geometry.index
      ? mesh.geometry.toNonIndexed()
      : new THREE.BufferGeometry().copy(mesh.geometry);
    geo.applyMatrix4(new THREE.Matrix4().multiplyMatrices(toLocal, mesh.matrixWorld));
    const material = mesh.material as THREE.Material;
    let bucket = buckets.get(material);
    if (!bucket) {
      bucket = { geos: [], cast: false, receive: false, order: 0 };
      buckets.set(material, bucket);
    }
    bucket.geos.push(geo);
    bucket.cast ||= mesh.castShadow;
    bucket.receive ||= mesh.receiveShadow;
    bucket.order = Math.max(bucket.order, mesh.renderOrder);
    sources.push(mesh);
  });
  const usedGeometries = new Set<THREE.BufferGeometry>();
  sources.forEach((mesh) => {
    usedGeometries.add(mesh.geometry);
    mesh.removeFromParent();
  });
  usedGeometries.forEach((g) => g.dispose());

  buckets.forEach(({ geos, cast, receive, order }, material) => {
    const common = Object.keys(geos[0].attributes).filter((name) => geos.every((g) => g.hasAttribute(name)));
    geos.forEach((g) =>
      Object.keys(g.attributes).forEach((name) => {
        if (!common.includes(name)) g.deleteAttribute(name);
      })
    );
    const geometry = mergeGeometries(geos, false);
    geos.forEach((g) => g.dispose());
    if (!geometry) return;
    const mesh = new THREE.Mesh(geometry, material);
    mesh.castShadow = cast;
    mesh.receiveShadow = receive;
    mesh.renderOrder = order;
    group.add(mesh);
  });
}

/* -------------------------------------------------------------------------- */
/* Canvas textures                                                             */
/* -------------------------------------------------------------------------- */

function canvas2d(w: number, h: number): [HTMLCanvasElement, CanvasRenderingContext2D] {
  const canvas = document.createElement('canvas');
  canvas.width = Math.round(w);
  canvas.height = Math.round(h);
  return [canvas, canvas.getContext('2d')!];
}

function colorTexture(canvas: HTMLCanvasElement, anisotropy = 8): THREE.CanvasTexture {
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = anisotropy;
  return tex;
}

function createDarkStudioEnvMap(renderer: THREE.WebGLRenderer): THREE.WebGLRenderTarget {
  const [canvas, ctx] = canvas2d(1024, 512);
  ctx.fillStyle = '#040508';
  ctx.fillRect(0, 0, 1024, 512);

  const g1 = ctx.createRadialGradient(512, 85, 10, 512, 85, 240);
  g1.addColorStop(0, '#ffffff');
  g1.addColorStop(0.3, 'rgba(220, 235, 255, 0.78)');
  g1.addColorStop(1, 'rgba(0, 0, 0, 0)');
  ctx.fillStyle = g1;
  ctx.fillRect(0, 0, 1024, 512);

  const g2 = ctx.createRadialGradient(170, 240, 10, 170, 240, 190);
  g2.addColorStop(0, '#00ffd5');
  g2.addColorStop(0.35, 'rgba(0, 212, 170, 0.4)');
  g2.addColorStop(1, 'rgba(0, 0, 0, 0)');
  ctx.fillStyle = g2;
  ctx.fillRect(0, 0, 1024, 512);

  const g3 = ctx.createRadialGradient(850, 210, 10, 850, 210, 190);
  g3.addColorStop(0, '#ffffff');
  g3.addColorStop(0.3, 'rgba(56, 189, 248, 0.45)');
  g3.addColorStop(1, 'rgba(0, 0, 0, 0)');
  ctx.fillStyle = g3;
  ctx.fillRect(0, 0, 1024, 512);

  ctx.fillStyle = 'rgba(255, 255, 255, 0.85)';
  ctx.fillRect(100, 50, 820, 14);

  const envTex = new THREE.CanvasTexture(canvas);
  envTex.mapping = THREE.EquirectangularReflectionMapping;
  const pmrem = new THREE.PMREMGenerator(renderer);
  const target = pmrem.fromEquirectangular(envTex);
  envTex.dispose();
  pmrem.dispose();
  return target;
}

/** Fine diagonal ridges of an FDM print, used as a bump map on the case. */
function createPrintLinesTexture(): THREE.CanvasTexture {
  const [canvas, ctx] = canvas2d(512, 512);
  ctx.fillStyle = '#808080';
  ctx.fillRect(0, 0, 512, 512);
  ctx.strokeStyle = '#9a9a9a';
  ctx.lineWidth = 1.6;
  for (let i = -512; i < 512; i += 5) {
    ctx.beginPath();
    ctx.moveTo(i, 0);
    ctx.lineTo(i + 512, 512);
    ctx.stroke();
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(3, 3);
  return tex;
}

type Pt = [number, number];

/** Fills a triangle with parallel print lines at `angle` (canvas pixels). */
function hatchTriangle(
  ctx: CanvasRenderingContext2D,
  tri: [Pt, Pt, Pt],
  angle: number,
  spacing: number,
  fill: string,
  line: string,
  lineWidth: number
): void {
  const path = new Path2D();
  path.moveTo(tri[0][0], tri[0][1]);
  path.lineTo(tri[1][0], tri[1][1]);
  path.lineTo(tri[2][0], tri[2][1]);
  path.closePath();
  const cx = (tri[0][0] + tri[1][0] + tri[2][0]) / 3;
  const cy = (tri[0][1] + tri[1][1] + tri[2][1]) / 3;
  const reach = Math.max(...tri.map(([x, y]) => Math.hypot(x - cx, y - cy))) + spacing;
  const dx = Math.cos(angle);
  const dy = Math.sin(angle);
  ctx.save();
  ctx.clip(path);
  ctx.fillStyle = fill;
  ctx.fill(path);
  ctx.strokeStyle = line;
  ctx.lineWidth = lineWidth;
  ctx.beginPath();
  for (let s = -reach; s <= reach; s += spacing) {
    const px = cx - dy * s;
    const py = cy + dx * s;
    ctx.moveTo(px - dx * reach, py - dy * reach);
    ctx.lineTo(px + dx * reach, py + dy * reach);
  }
  ctx.stroke();
  ctx.restore();
}

/** Print direction of a facet: one of four directions with a little wobble. */
function facetAngle(rand: () => number): number {
  return Math.floor(rand() * 4) * (Math.PI / 4) + (rand() - 0.5) * 0.18;
}

/**
 * Print pattern of the faceted lid: every triangle has its own line direction (bump)
 * and its own gloss (roughness in G, metalness in B), which is what makes the
 * printed triangles flash grey and silver in the photos.
 */
function createFacetMaps(geo: THREE.BufferGeometry, seed: number): {
  color: THREE.CanvasTexture;
  bump: THREE.CanvasTexture;
  surface: THREE.CanvasTexture;
} {
  const size = 1024;
  const [colorCanvas, color] = canvas2d(size, size);
  const [bumpCanvas, bump] = canvas2d(size, size);
  const [surfaceCanvas, surface] = canvas2d(size, size);
  color.fillStyle = '#16181d';
  color.fillRect(0, 0, size, size);
  bump.fillStyle = '#7a7a7a';
  bump.fillRect(0, 0, size, size);
  surface.fillStyle = 'rgb(0, 150, 30)';
  surface.fillRect(0, 0, size, size);
  const rand = mulberry32(seed);
  const uv = geo.getAttribute('uv');
  const mix = (a: number, b: number, k: number) => Math.round(a + (b - a) * k);
  for (let i = 0; i < uv.count; i += 3) {
    const tri = [0, 1, 2].map((k) => [uv.getX(i + k) * size, (1 - uv.getY(i + k)) * size] as Pt) as [
      Pt,
      Pt,
      Pt,
    ];
    // Black plastic; some triangles were printed glossy and read as grey-blue silver.
    const gloss = Math.pow(rand(), 1.3);
    const tint = `rgb(${mix(22, 150, gloss)}, ${mix(25, 160, gloss)}, ${mix(31, 180, gloss)})`;
    const rough = Math.round(255 * (0.64 - 0.42 * gloss));
    const metal = Math.round(255 * (0.08 + 0.72 * gloss));
    const flat = `rgb(0, ${rough}, ${metal})`;
    hatchTriangle(color, tri, 0, size, tint, tint, 1);
    hatchTriangle(surface, tri, 0, size, flat, flat, 1);
    hatchTriangle(bump, tri, facetAngle(rand), 10, '#767676', '#a4a4a4', 3.4);
  }
  const colorTex = colorTexture(colorCanvas);
  const bumpTex = new THREE.CanvasTexture(bumpCanvas);
  bumpTex.anisotropy = 8;
  const surfaceTex = new THREE.CanvasTexture(surfaceCanvas);
  surfaceTex.anisotropy = 8;
  return { color: colorTex, bump: bumpTex, surface: surfaceTex };
}

/** Printed triangle facets on the underside of the base plate (colour map). */
function createFacetTexture(seed: number): THREE.CanvasTexture {
  const size = 1024;
  const [canvas, ctx] = canvas2d(size, size);
  const rand = mulberry32(seed);
  ctx.fillStyle = '#16181d';
  ctx.fillRect(0, 0, size, size);
  const n = 8;
  const step = size / n;
  const pts: Pt[][] = [];
  for (let i = 0; i <= n; i++) {
    const row: Pt[] = [];
    for (let j = 0; j <= n; j++) {
      const edge = i === 0 || j === 0 || i === n || j === n;
      row.push([
        j * step + (edge ? 0 : (rand() - 0.5) * step * 0.75),
        i * step + (edge ? 0 : (rand() - 0.5) * step * 0.75),
      ]);
    }
    pts.push(row);
  }
  const fillTri = (a: Pt, b: Pt, c: Pt) => {
    const v = 18 + Math.floor(rand() * 22);
    const base = `rgb(${v}, ${v + 2}, ${v + 6})`;
    const lineV = v + 14 + Math.floor(rand() * 26);
    const lines = `rgb(${lineV}, ${lineV + 3}, ${lineV + 9})`;
    hatchTriangle(ctx, [a, b, c], facetAngle(rand), 9, base, lines, 2.2);
  };
  for (let i = 0; i < n; i++) {
    for (let j = 0; j < n; j++) {
      const a = pts[i][j];
      const b = pts[i][j + 1];
      const c = pts[i + 1][j];
      const d = pts[i + 1][j + 1];
      if (rand() < 0.5) {
        fillTri(a, c, b);
        fillTri(b, c, d);
      } else {
        fillTri(a, c, d);
        fillTri(a, d, b);
      }
    }
  }
  const tex = colorTexture(canvas);
  // ExtrudeGeometry caps use shape coordinates as UVs: map the whole plate once.
  const span = u(CASE.size);
  tex.repeat.set(1 / span, 1 / span);
  tex.offset.set(0.5, 0.5);
  return tex;
}

/** Top side of the main board: solder mask, traces, vias and the silkscreen. */
function createPCBTexture(): THREE.CanvasTexture {
  const S = 32;
  const W = BOARD.w;
  const D = BOARD.d;
  const [canvas, ctx] = canvas2d(W * S, D * S);
  const X = (x: number) => (x + W / 2) * S;
  const Z = (z: number) => (z + D / 2) * S;

  ctx.fillStyle = '#127034';
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.fillStyle = 'rgba(46, 160, 86, 0.2)';
  ctx.fillRect(X(-12.4), Z(-0.6), X(12.4) - X(-12.4), Z(15.4) - Z(-0.6));

  ctx.strokeStyle = '#239a50';
  ctx.lineWidth = 0.34 * S;
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';
  const traces: [number, number][][] = [
    [[-3.6, 8.8], [-3.6, 7.8], [-1.4, 7.8]],
    [[3.6, 8.8], [3.6, 7.8], [1.4, 7.8]],
    [[-1.0, 5.6], [-1.0, 4.2], [-3.2, 4.2]],
    [[1.0, 5.6], [1.0, 2.8]],
    [[-8.4, 1.6], [-11.0, 1.6], [-11.0, 0.8]],
    [[-8.4, 3.6], [-11.0, 3.6], [-11.0, 4.4]],
    [[3.0, 1.4], [5.4, 1.4], [6.8, 2.8]],
    [[2.6, 0.4], [2.6, -0.6], [6.2, -0.6], [7.0, -1.4]],
    [[-6.0, 0.6], [-6.0, -0.4], [-8.8, -0.4]],
    [[8.6, -0.8], [9.6, -1.8], [9.6, -9.2]],
    [[-9.6, -1.6], [-10.6, -2.6], [-10.6, -8.4]],
    [[-3.4, 10.2], [-6.4, 10.2], [-8.0, 11.6]],
    [[3.4, 10.2], [6.4, 10.2], [8.0, 11.6]],
    [[-12.2, 9.6], [-12.2, -4.0]],
  ];
  traces.forEach((t) => {
    ctx.beginPath();
    t.forEach(([x, z], i) => (i === 0 ? ctx.moveTo(X(x), Z(z)) : ctx.lineTo(X(x), Z(z))));
    ctx.stroke();
  });

  const vias: [number, number][] = [
    [-2.4, 5.0], [2.2, 5.2], [-7.6, 6.8], [5.2, 7.0], [9.0, 4.4], [-10.6, -4.6],
    [10.4, 1.8], [-3.8, 0.8], [3.6, -1.8], [0.0, 10.8], [-6.8, 9.4], [6.8, 9.4],
    [-12.0, 8.6], [11.4, -3.4], [-4.8, -0.6], [4.8, 4.8],
  ];
  vias.forEach(([x, z]) => {
    ctx.fillStyle = '#cfd4da';
    ctx.beginPath();
    ctx.arc(X(x), Z(z), 0.34 * S, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#0a2414';
    ctx.beginPath();
    ctx.arc(X(x), Z(z), 0.16 * S, 0, Math.PI * 2);
    ctx.fill();
  });

  const silk = '#eef3ee';
  ctx.strokeStyle = silk;
  ctx.lineWidth = 0.14 * S;
  const box = (x0: number, z0: number, x1: number, z1: number) =>
    ctx.strokeRect(X(x0), Z(z0), X(x1) - X(x0), Z(z1) - Z(z0));
  box(-8.8, 0.3, -2.8, 5.3);
  box(-0.2, 0.2, 3.4, 2.6);
  box(-1.9, 5.4, 1.9, 7.8);
  box(9.9, -10.3, 13.0, -1.2);

  const label = (text: string, x: number, z: number, size = 0.8, rot = 0) => {
    ctx.save();
    ctx.translate(X(x), Z(z));
    ctx.rotate(rot);
    ctx.font = `600 ${size * S}px "JetBrains Mono", Consolas, monospace`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillStyle = silk;
    ctx.fillText(text, 0, 0);
    ctx.restore();
  };
  const up = -Math.PI / 2;
  label('R16', -9.7, -11.0, 0.75, up);
  label('C1', -9.6, -7.6, 0.75, up);
  label('STDBY', -12.75, 0.6, 0.7, up);
  label('CHRG', -12.75, 4.7, 0.7, up);
  label('R13', -9.9, 3.0, 0.7, up);
  label('C11', -1.9, 4.9, 0.7);
  label('C17', 3.9, -1.5, 0.7);
  label('U9', 1.6, 3.3, 0.7);
  label('U2', 2.9, 6.6, 0.7);
  label('GND', 8.55, 3.6, 0.7, up);
  label('VDD', 8.55, 6.0, 0.7, up);
  label('S1', -8.0, 10.8, 0.8);
  label('S2', 8.0, 10.8, 0.8);
  label('C4', -6.0, 7.6, 0.65);
  label('C5', 4.6, 7.6, 0.65);
  label('R1', -9.4, 7.2, 0.65);
  label('R8', 4.6, 2.6, 0.6);
  label('R9', 6.0, 2.6, 0.6);

  // "SuGuard.Health" knocked out of a silkscreen bar along the right edge.
  ctx.save();
  ctx.translate(X(12.1), Z(5.0));
  ctx.rotate(up);
  ctx.fillStyle = silk;
  ctx.fillRect(-5.6 * S, -0.82 * S, 11.2 * S, 1.64 * S);
  ctx.fillStyle = '#127034';
  ctx.font = `700 ${1.2 * S}px Inter, Arial, sans-serif`;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText('SuGuard.Health', 0, 0.06 * S);
  ctx.restore();

  return colorTexture(canvas, 16);
}

/** Can of the ESP32-C3-WROOM-02 module (16.5 × 13.5 mm) with its laser marking. */
function createESP32ShieldTexture(): THREE.CanvasTexture {
  const S = 32;
  const [canvas, ctx] = canvas2d(16.5 * S, 13.5 * S);
  const w = canvas.width;
  const h = canvas.height;
  const grad = ctx.createLinearGradient(0, 0, w, h);
  grad.addColorStop(0, '#d5d9df');
  grad.addColorStop(0.5, '#bfc4cb');
  grad.addColorStop(1, '#cdd2d8');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, w, h);
  ctx.strokeStyle = 'rgba(255, 255, 255, 0.18)';
  ctx.lineWidth = 1;
  for (let y = 0; y < h; y += 3) {
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(w, y);
    ctx.stroke();
  }

  const ink = 'rgba(40, 44, 52, 0.88)';
  const lx = 3.0 * S;
  const ly = 2.2 * S;
  ctx.fillStyle = ink;
  ctx.beginPath();
  ctx.arc(lx, ly, 0.85 * S, 0, Math.PI * 2);
  ctx.fill();
  ctx.strokeStyle = '#cfd4da';
  ctx.lineWidth = 0.16 * S;
  [0.35, 0.58, 0.8].forEach((r) => {
    ctx.beginPath();
    ctx.arc(lx - 0.55 * S, ly + 0.55 * S, r * S * 1.2, -Math.PI / 2, 0);
    ctx.stroke();
  });
  ctx.fillStyle = ink;
  ctx.textBaseline = 'middle';
  ctx.font = `700 ${1.35 * S}px Arial, sans-serif`;
  ctx.fillText('ESPRESSIF', 4.3 * S, 2.25 * S);
  ctx.font = `600 ${1.08 * S}px Arial, sans-serif`;
  ctx.fillText('ESP32-C3-WROOM-02', 1.3 * S, 4.4 * S);
  ctx.font = `700 ${1.0 * S}px Arial, sans-serif`;
  ctx.fillText('CE', 1.3 * S, 6.2 * S);
  ctx.font = `500 ${0.55 * S}px Arial, sans-serif`;
  ctx.fillText('FCC ID: 2AC7Z-ESPC3WROOM', 1.3 * S, 7.9 * S);
  ctx.fillText('IC: 21098-ESPC3WROOM', 1.3 * S, 8.8 * S);
  ctx.font = `600 ${0.8 * S}px Arial, sans-serif`;
  ctx.fillText('M4H4', 2.6 * S, 11.9 * S);
  ctx.beginPath();
  ctx.arc(1.4 * S, 11.6 * S, 0.22 * S, 0, Math.PI * 2);
  ctx.fill();

  // Data Matrix code.
  const rand = mulberry32(7);
  const cells = 14;
  const cell = (4.2 * S) / cells;
  const ox = 11.0 * S;
  const oy = 7.6 * S;
  for (let r = 0; r < cells; r++) {
    for (let c = 0; c < cells; c++) {
      const finder = c === 0 || r === cells - 1;
      const timing = (r === 0 && c % 2 === 0) || (c === cells - 1 && r % 2 === 1);
      if (finder || timing || (r > 0 && c < cells - 1 && rand() < 0.5)) {
        ctx.fillRect(ox + c * cell, oy + r * cell, cell + 0.5, cell + 0.5);
      }
    }
  }
  return colorTexture(canvas, 16);
}

/** PCB antenna of the module (18 × 6 mm): black laminate with a faint meander. */
function createAntennaTexture(): THREE.CanvasTexture {
  const S = 32;
  const [canvas, ctx] = canvas2d(18 * S, 6 * S);
  ctx.fillStyle = '#0d0f12';
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.strokeStyle = '#2c313a';
  ctx.lineWidth = 0.5 * S;
  ctx.beginPath();
  const top = 1.0 * S;
  const bottom = 4.6 * S;
  let x = 2.0 * S;
  ctx.moveTo(x, 5.6 * S);
  ctx.lineTo(x, top);
  for (let i = 0; i < 5; i++) {
    x += 1.4 * S;
    ctx.lineTo(x, top);
    ctx.lineTo(x, bottom);
    x += 1.4 * S;
    ctx.lineTo(x, bottom);
    ctx.lineTo(x, top);
  }
  ctx.lineTo(x + 1.6 * S, top);
  ctx.stroke();
  return colorTexture(canvas);
}

/** Print on the 502030 pouch (20 × 26 mm), as on the cell in the photo. */
function createBatteryLabelTexture(): THREE.CanvasTexture {
  const S = 32;
  const [canvas, ctx] = canvas2d(20 * S, 26 * S);
  const grad = ctx.createLinearGradient(0, 0, canvas.width, 0);
  grad.addColorStop(0, '#c9ced5');
  grad.addColorStop(0.5, '#e3e7eb');
  grad.addColorStop(1, '#c3c8cf');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.save();
  ctx.translate(canvas.width / 2, canvas.height / 2);
  ctx.rotate(Math.PI / 2);
  ctx.fillStyle = '#1b1d22';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = `700 ${2.0 * S}px Arial, sans-serif`;
  ctx.fillText('502030  3.7V', 0, -3.4 * S);
  ctx.font = `600 ${1.7 * S}px Arial, sans-serif`;
  ctx.fillText('200mAh  0.74Wh', 0, -0.4 * S);
  ctx.font = `700 ${1.5 * S}px Arial, sans-serif`;
  ctx.fillText('Li-Polymer', 0, 2.4 * S);
  ctx.font = `700 ${2.2 * S}px Arial, sans-serif`;
  ctx.fillText('+', -10.5 * S, 5.6 * S);
  ctx.fillText('−', 10.5 * S, 5.6 * S);
  ctx.font = `700 ${1.6 * S}px Arial, sans-serif`;
  ctx.fillText('CE', 0, 5.6 * S);
  ctx.restore();
  return colorTexture(canvas);
}

/* -------------------------------------------------------------------------- */
/* Material fading and cleanup                                                 */
/* -------------------------------------------------------------------------- */

/** Gives a group its own copies of its materials, so each layer fades on its own. */
function isolateMaterials(group: THREE.Object3D): THREE.Material[] {
  const copies = new Map<THREE.Material, THREE.Material>();
  group.traverse((obj) => {
    const mesh = obj as THREE.Mesh;
    if (!mesh.isMesh) return;
    const swap = (src: THREE.Material) => {
      let copy = copies.get(src);
      if (!copy) {
        copy = src.clone();
        copy.transparent = true;
        copy.userData.baseOpacity = src.opacity;
        copies.set(src, copy);
      }
      return copy;
    };
    mesh.material = Array.isArray(mesh.material) ? mesh.material.map(swap) : swap(mesh.material);
  });
  return [...copies.values()];
}

function setAlpha(materials: THREE.Material[], alpha: number): void {
  materials.forEach((m) => {
    const base = (m.userData.baseOpacity as number | undefined) ?? 1;
    m.opacity = base * alpha;
    // Faded layers must not hide what is behind them.
    m.depthWrite = base > 0.99 && alpha > 0.99;
  });
}

function disposeScene(scene: THREE.Scene): void {
  const textures = new Set<THREE.Texture>();
  const materials = new Set<THREE.Material>();
  scene.traverse((obj) => {
    const mesh = obj as THREE.Mesh;
    if (mesh.geometry) mesh.geometry.dispose();
    const mat = mesh.material;
    if (mat) (Array.isArray(mat) ? mat : [mat]).forEach((m) => materials.add(m));
  });
  materials.forEach((m) => {
    Object.values(m).forEach((v) => {
      if (v instanceof THREE.Texture) textures.add(v);
    });
    m.dispose();
  });
  textures.forEach((t) => t.dispose());
}

export const Bracelet3DShowcase: React.FC<{ lang: Language }> = ({ lang }) => {
  const sectionRef = useRef<HTMLDivElement>(null);
  const canvasWrapperRef = useRef<HTMLDivElement>(null);
  const textContentRef = useRef<HTMLDivElement>(null);

  const [activeStage, setActiveStage] = useState<number>(0);
  const [xrayMode, setXrayMode] = useState<boolean>(false);

  const smoothScrollRef = useRef<{ value: number }>({ value: 0 });
  const activeStageRef = useRef<number>(0);
  const xrayModeRef = useRef<boolean>(false);

  const t = contentByLang[lang];

  useEffect(() => {
    xrayModeRef.current = xrayMode;
  }, [xrayMode]);

  useEffect(() => {
    if (!textContentRef.current) return;
    const elems = textContentRef.current.querySelectorAll('.gsap-reveal-item');
    gsap.killTweensOf(elems);
    gsap.fromTo(
      elems,
      { y: 28, opacity: 0, filter: 'blur(6px)' },
      {
        y: 0,
        opacity: 1,
        filter: 'blur(0px)',
        duration: 0.65,
        stagger: 0.07,
        ease: 'power3.out',
      }
    );
  }, [activeStage, lang]);

  useEffect(() => {
    const smooth = smoothScrollRef.current;
    const onScroll = () => {
      if (!sectionRef.current) return;
      const rect = sectionRef.current.getBoundingClientRect();
      const totalScrollable = sectionRef.current.offsetHeight - window.innerHeight;
      if (totalScrollable <= 0) return;

      const rawProgress = THREE.MathUtils.clamp(-rect.top / totalScrollable, 0, 1);

      gsap.to(smooth, {
        value: rawProgress,
        duration: 0.42,
        ease: 'power2.out',
        overwrite: true,
      });

      const nextStage = Math.min(4, Math.floor(rawProgress * 4.99));
      if (nextStage !== activeStageRef.current) {
        activeStageRef.current = nextStage;
        setActiveStage(nextStage);
      }
    };

    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();
    return () => {
      window.removeEventListener('scroll', onScroll);
      gsap.killTweensOf(smooth);
    };
  }, []);

  useEffect(() => {
    const mount = canvasWrapperRef.current;
    if (!mount) return;

    const reduceMotion =
      typeof window.matchMedia === 'function' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(
      32,
      mount.clientWidth / Math.max(1, mount.clientHeight),
      0.1,
      100
    );

    // Camera distance multiplier: narrow screens pull back so the model fits the width.
    let fit = 1;
    const updateCameraOffset = () => {
      const w = mount.clientWidth;
      const h = Math.max(1, mount.clientHeight);
      camera.aspect = w / h;
      if (w > 1024) {
        // Text sits on the right: keep the model in the left part of the frame.
        camera.setViewOffset(w, h, w * 0.21, 0, w, h);
        fit = 1;
      } else {
        // Text sits at the bottom: lift the model into the upper part of the frame.
        camera.setViewOffset(w, h, 0, h * 0.2, w, h);
        fit = Math.max(1, 0.75 / camera.aspect);
      }
      camera.updateProjectionMatrix();
    };
    updateCameraOffset();

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({
        antialias: true,
        alpha: true,
        powerPreference: 'high-performance',
      });
    } catch {
      // No WebGL: the section keeps its text and simply shows no model.
      return;
    }
    renderer.setSize(mount.clientWidth, mount.clientHeight);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.2;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFShadowMap;
    mount.appendChild(renderer.domElement);

    const envTarget = createDarkStudioEnvMap(renderer);
    scene.environment = envTarget.texture;

    const keyLight = new THREE.DirectionalLight(0xffffff, 2.4);
    keyLight.position.set(5, 10, 7);
    keyLight.castShadow = true;
    keyLight.shadow.mapSize.set(1024, 1024);
    keyLight.shadow.bias = -0.0005;
    keyLight.shadow.normalBias = 0.02;
    scene.add(keyLight);

    const tealRim = new THREE.SpotLight(0x00d4aa, 5.0, 24, Math.PI / 3, 0.6);
    tealRim.position.set(-6, 5, -5);
    scene.add(tealRim);

    const blueFill = new THREE.PointLight(0x38bdf8, 2.0, 18);
    blueFill.position.set(5, -4, 4);
    scene.add(blueFill);

    const frontFill = new THREE.DirectionalLight(0xdbe7ff, 0.6);
    frontFill.position.set(-3, 2, 9);
    scene.add(frontFill);

    /* ------------------------------ shared materials ------------------------------ */
    const printLines = createPrintLinesTexture();

    const caseMat = new THREE.MeshPhysicalMaterial({
      color: 0x15171c,
      roughness: 0.62,
      metalness: 0.08,
      bumpMap: printLines,
      bumpScale: 0.15,
      clearcoat: 0.08,
      envMapIntensity: 1.3,
    });
    // Low-poly lid: almost flat facets, each printed in its own direction and gloss.
    const facetGeo = createFacetedSurface(
      u(CASE.size - 0.7),
      u(CASE.radius - 0.35),
      8,
      u(0.5),
      2027
    );
    const facetMaps = createFacetMaps(facetGeo, 2027);
    const facetMat = new THREE.MeshPhysicalMaterial({
      map: facetMaps.color,
      roughness: 1,
      metalness: 1,
      roughnessMap: facetMaps.surface,
      metalnessMap: facetMaps.surface,
      bumpMap: facetMaps.bump,
      bumpScale: 0.9,
      flatShading: true,
      clearcoat: 0.2,
      clearcoatRoughness: 0.4,
      envMapIntensity: 1.9,
    });
    const baseMat = new THREE.MeshPhysicalMaterial({
      map: createFacetTexture(11),
      roughness: 0.5,
      metalness: 0.15,
      bumpMap: printLines,
      bumpScale: 0.003,
      envMapIntensity: 1.3,
    });
    const strapMat = new THREE.MeshPhysicalMaterial({
      color: 0x0e0f12,
      roughness: 0.78,
      metalness: 0.02,
      clearcoat: 0.06,
      envMapIntensity: 1.0,
    });
    const holeMat = new THREE.MeshBasicMaterial({ color: 0x050608 });
    const chromeMat = new THREE.MeshStandardMaterial({
      color: 0xeef2f6,
      metalness: 1.0,
      roughness: 0.12,
      envMapIntensity: 2.2,
    });
    const solderMat = new THREE.MeshStandardMaterial({
      color: 0xd7dbe1,
      metalness: 0.95,
      roughness: 0.24,
      envMapIntensity: 1.8,
    });
    const goldMat = new THREE.MeshStandardMaterial({
      color: 0xffc72c,
      metalness: 1.0,
      roughness: 0.14,
      envMapIntensity: 2.2,
    });
    const icMat = new THREE.MeshStandardMaterial({ color: 0x16181d, roughness: 0.38 });
    const dotMat = new THREE.MeshBasicMaterial({ color: 0x9aa3ae });
    const capMat = new THREE.MeshStandardMaterial({ color: 0xa9845a, roughness: 0.5 });
    const resMat = new THREE.MeshStandardMaterial({ color: 0x111318, roughness: 0.4 });

    const rootGroup = new THREE.Group();
    scene.add(rootGroup);

    /* ------------------------------ cover ------------------------------ */
    const topCoverGroup = new THREE.Group();
    [
      ...wallBand(CASE.baseTop, CASE.slotTop, [PORT_SLOT]),
      ...wallBand(CASE.slotTop, CASE.notchTop, [USB_NOTCH]),
      ...wallBand(CASE.notchTop, CASE.roofBottom),
    ].forEach((geo) => {
      const wall = new THREE.Mesh(geo, caseMat);
      wall.castShadow = true;
      topCoverGroup.add(wall);
    });
    const roofBevel = 0.35;
    const roof = new THREE.Mesh(
      roundedPlate(CASE.size, CASE.size, CASE.roofTop - CASE.roofBottom, CASE.radius, roofBevel),
      caseMat
    );
    roof.position.y = u(CASE.roofBottom);
    roof.castShadow = true;
    topCoverGroup.add(roof);
    const facets = new THREE.Mesh(facetGeo, facetMat);
    facets.position.y = u(CASE.roofTop) + 0.001;
    facets.castShadow = true;
    topCoverGroup.add(facets);
    rootGroup.add(topCoverGroup);

    /* ------------------------------ battery ------------------------------ */
    const batteryGroup = new THREE.Group();
    const pouchLen = BATTERY.l - 4;
    const foilMat = new THREE.MeshPhysicalMaterial({
      color: 0xd6dbe1,
      metalness: 0.85,
      roughness: 0.3,
      clearcoat: 0.4,
      envMapIntensity: 1.8,
    });
    const pouch = new THREE.Mesh(roundedPlate(BATTERY.w, pouchLen, BATTERY.t, 1.2, 0.6), foilMat);
    pouch.position.set(0, -u(BATTERY.t / 2), -u(BATTERY.l / 2 - pouchLen / 2));
    pouch.castShadow = true;
    batteryGroup.add(pouch);
    const cellLabel = new THREE.Mesh(
      new THREE.PlaneGeometry(u(BATTERY.w - 1.6), u(pouchLen - 1.6)),
      new THREE.MeshStandardMaterial({
        map: createBatteryLabelTexture(),
        metalness: 0.55,
        roughness: 0.32,
        envMapIntensity: 1.4,
      })
    );
    cellLabel.rotation.x = -Math.PI / 2;
    cellLabel.position.set(0, u(BATTERY.t / 2) + 0.002, pouch.position.z);
    batteryGroup.add(cellLabel);

    // Protection board at the end of the cell, wrapped in amber Kapton.
    const pcmZ = BATTERY.l / 2 - 2.0;
    const pcmBoard = new THREE.Mesh(
      new THREE.BoxGeometry(u(BATTERY.w - 2), u(0.6), u(3.2)),
      new THREE.MeshStandardMaterial({ color: 0x14532d, roughness: 0.35 })
    );
    pcmBoard.position.set(0, u(0.4), u(pcmZ));
    batteryGroup.add(pcmBoard);
    const dw01 = createIC(2.9, 1.6, 1.0, 3, 3, icMat, solderMat, dotMat);
    dw01.position.set(-u(3.0), u(0.7), u(pcmZ));
    const mosfet = createIC(3.0, 2.2, 1.0, 4, 4, icMat, solderMat, dotMat);
    mosfet.position.set(u(2.6), u(0.7), u(pcmZ));
    batteryGroup.add(dw01, mosfet);
    const kapton = new THREE.Mesh(
      roundedPlate(BATTERY.w + 0.4, 5.2, BATTERY.t + 0.3, 1.0, 0.4),
      new THREE.MeshPhysicalMaterial({
        color: 0xf2a20c,
        transparent: true,
        opacity: 0.72,
        roughness: 0.16,
        metalness: 0.05,
        clearcoat: 1.0,
        envMapIntensity: 1.6,
      })
    );
    kapton.position.set(0, -u((BATTERY.t + 0.3) / 2), u(pcmZ - 0.2));
    batteryGroup.add(kapton);

    // Leads from the protection board down to the VDD / GND pads of the main board.
    const padInBattery = (padX: number, padZ: number) =>
      new THREE.Vector3(
        u(padX),
        u(BOARD.y + BOARD.t / 2 - BATTERY.y + 0.4),
        u(BOARD.z + padZ - BATTERY.z)
      );
    const leads: [number, number, number, number][] = [
      [3.2, 0xdc2626, 6.8, 6.0],
      [5.4, 0x18181b, 6.8, 3.6],
    ];
    leads.forEach(([x, color, padX, padZ]) => {
      const end = padInBattery(padX, padZ);
      const curve = new THREE.CatmullRomCurve3([
        new THREE.Vector3(u(x), u(0.6), u(BATTERY.l / 2 + 0.2)),
        new THREE.Vector3(u(x + 1.0), u(0.2), u(BATTERY.l / 2 + 2.4)),
        new THREE.Vector3(end.x - u(0.4), u(-3.6), end.z + u(4.0)),
        end,
      ]);
      batteryGroup.add(
        new THREE.Mesh(
          new THREE.TubeGeometry(curve, 40, u(0.55), 10, false),
          new THREE.MeshStandardMaterial({ color, roughness: 0.35 })
        )
      );
    });
    rootGroup.add(batteryGroup);

    /* ------------------------------ main PCB ------------------------------ */
    const pcbGroup = new THREE.Group();
    const board = new THREE.Mesh(
      roundedPlate(BOARD.w, BOARD.d, BOARD.t, 1.2, 0.12),
      new THREE.MeshPhysicalMaterial({
        color: 0x127034,
        roughness: 0.3,
        metalness: 0.08,
        clearcoat: 0.7,
        clearcoatRoughness: 0.15,
        envMapIntensity: 1.5,
      })
    );
    board.position.y = -u(BOARD.t / 2);
    board.castShadow = true;
    board.receiveShadow = true;
    pcbGroup.add(board);
    const boardTopY = u(BOARD.t / 2);
    const silkscreen = new THREE.Mesh(
      new THREE.PlaneGeometry(u(BOARD.w - 0.3), u(BOARD.d - 0.3)),
      new THREE.MeshPhysicalMaterial({
        map: createPCBTexture(),
        roughness: 0.28,
        metalness: 0.06,
        clearcoat: 0.65,
        clearcoatRoughness: 0.15,
      })
    );
    silkscreen.rotation.x = -Math.PI / 2;
    silkscreen.position.y = boardTopY + 0.0015;
    silkscreen.receiveShadow = true;
    pcbGroup.add(silkscreen);

    // Plated mounting holes in the four corners.
    [
      [-11.3, -13.9],
      [11.3, -13.9],
      [-11.3, 13.9],
      [11.3, 13.9],
    ].forEach(([x, z]) => {
      const ring = new THREE.Mesh(new THREE.CylinderGeometry(u(1.6), u(1.6), u(BOARD.t + 0.2), 28), solderMat);
      ring.position.set(u(x), 0, u(z));
      const hole = new THREE.Mesh(new THREE.CylinderGeometry(u(1.1), u(1.1), u(BOARD.t + 0.3), 24), holeMat);
      hole.position.set(u(x), 0, u(z));
      pcbGroup.add(ring, hole);
    });

    // ESP32-C3-WROOM-02: 18 × 20 mm, its PCB antenna overhanging the back edge.
    const espModule = new THREE.Group();
    const espPcb = new THREE.Mesh(
      new THREE.BoxGeometry(u(18), u(0.8), u(20)),
      new THREE.MeshStandardMaterial({ color: 0x101215, roughness: 0.45 })
    );
    espPcb.position.y = u(0.4);
    espModule.add(espPcb);
    const antenna = new THREE.Mesh(
      new THREE.PlaneGeometry(u(18), u(6)),
      new THREE.MeshStandardMaterial({ map: createAntennaTexture(), roughness: 0.42 })
    );
    antenna.rotation.x = -Math.PI / 2;
    antenna.position.set(0, u(0.8) + 0.0015, -u(7));
    espModule.add(antenna);
    const shield = new THREE.Mesh(new THREE.BoxGeometry(u(16.5), u(2.4), u(13.5)), [
      chromeMat,
      chromeMat,
      new THREE.MeshStandardMaterial({
        map: createESP32ShieldTexture(),
        metalness: 0.82,
        roughness: 0.3,
        envMapIntensity: 1.8,
      }),
      chromeMat,
      chromeMat,
      chromeMat,
    ]);
    shield.position.set(0, u(0.8 + 1.2), u(3.0));
    shield.castShadow = true;
    espModule.add(shield);
    const castGeo = new THREE.BoxGeometry(u(0.9), u(0.84), u(0.9));
    for (let i = 0; i < 9; i++) {
      const z = 9.0 - i * 1.5;
      [-1, 1].forEach((side) => {
        const pad = new THREE.Mesh(castGeo, solderMat);
        pad.position.set(side * u(9.0), u(0.42), u(z));
        espModule.add(pad);
      });
    }
    espModule.position.set(0, boardTopY, u(-11.2));
    pcbGroup.add(espModule);

    // USB-C receptacle on the front edge.
    const usb = new THREE.Group();
    const usbOuter = new THREE.Shape();
    roundedRectPath(usbOuter, u(8.94), u(3.26), u(1.5));
    const usbInner = new THREE.Path();
    roundedRectPath(usbInner, u(8.34), u(2.66), u(1.2));
    usbOuter.holes.push(usbInner);
    const usbShell = new THREE.Mesh(
      new THREE.ExtrudeGeometry(usbOuter, { depth: u(7.35), bevelEnabled: false, curveSegments: 10 }),
      chromeMat
    );
    usbShell.position.set(0, u(1.63), -u(7.35 / 2));
    usb.add(usbShell);
    const usbBack = new THREE.Mesh(new THREE.BoxGeometry(u(8.4), u(2.7), u(0.4)), holeMat);
    usbBack.position.set(0, u(1.63), -u(3.2));
    usb.add(usbBack);
    const tongue = new THREE.Mesh(
      new THREE.BoxGeometry(u(6.6), u(0.7), u(4.6)),
      new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.32 })
    );
    tongue.position.set(0, u(1.63), u(0.6));
    usb.add(tongue);
    const contactGeo = new THREE.BoxGeometry(u(0.25), u(0.74), u(3.6));
    for (let i = 0; i < 12; i++) {
      const contact = new THREE.Mesh(contactGeo, goldMat);
      contact.position.set(u(-2.75 + i * 0.5), u(1.63), u(0.9));
      usb.add(contact);
    }
    usb.position.set(0, boardTopY, u(BOARD.d / 2 + 0.3 - 7.35 / 2));
    pcbGroup.add(usb);

    // S1 (RESET) and S2 (BOOT) tactile switches either side of the USB-C.
    const tactBodyMat = new THREE.MeshStandardMaterial({ color: 0xe2e5ea, roughness: 0.3, metalness: 0.2 });
    const actuatorMat = new THREE.MeshStandardMaterial({ color: 0x2a2f38, roughness: 0.45 });
    [-8.0, 8.0].forEach((x) => {
      const sw = new THREE.Group();
      const body = new THREE.Mesh(new THREE.BoxGeometry(u(3.0), u(1.4), u(4.0)), tactBodyMat);
      body.position.y = u(0.7);
      const plate = new THREE.Mesh(new THREE.BoxGeometry(u(2.6), u(0.12), u(3.4)), chromeMat);
      plate.position.y = u(1.46);
      const knob = new THREE.Mesh(new THREE.CylinderGeometry(u(0.75), u(0.8), u(0.6), 20), actuatorMat);
      knob.position.y = u(1.8);
      sw.add(body, plate, knob);
      [-1, 1].forEach((sx) =>
        [-1, 1].forEach((sz) => {
          const leg = new THREE.Mesh(new THREE.BoxGeometry(u(0.6), u(0.25), u(0.6)), solderMat);
          leg.position.set(sx * u(1.7), u(0.12), sz * u(1.4));
          sw.add(leg);
        })
      );
      sw.position.set(u(x), boardTopY, u(13.8));
      pcbGroup.add(sw);
    });

    // Slide switch on the right edge (it cuts the battery's negative lead).
    const slideBody = new THREE.Mesh(
      new THREE.BoxGeometry(u(3.0), u(1.5), u(8.5)),
      new THREE.MeshStandardMaterial({ color: 0xaeb4bc, metalness: 0.85, roughness: 0.38, envMapIntensity: 1.4 })
    );
    slideBody.position.set(u(11.75), boardTopY + u(0.75), u(-5.8));
    const lever = new THREE.Mesh(
      new THREE.BoxGeometry(u(1.7), u(1.1), u(1.5)),
      new THREE.MeshStandardMaterial({ color: 0x23262d, roughness: 0.5 })
    );
    lever.position.set(u(14.05), boardTopY + u(0.75), u(-5.2));
    pcbGroup.add(slideBody, lever);

    // Charger, regulator and ESD protection.
    const tp4056 = createIC(4.9, 3.9, 1.5, 4, 4, icMat, solderMat, dotMat);
    tp4056.position.set(u(-5.8), boardTopY, u(2.8));
    const ldo = createIC(2.9, 1.6, 1.1, 2, 3, icMat, solderMat, dotMat);
    ldo.position.set(u(1.6), boardTopY, u(1.4));
    const esd = createIC(2.9, 1.6, 1.1, 3, 3, icMat, solderMat, dotMat);
    esd.position.set(u(0.0), boardTopY, u(6.6));
    pcbGroup.add(tp4056, ldo, esd);

    // STDBY (green) and CHRG (red) LEDs on the left edge.
    [
      [0.6, 0x4ade80],
      [4.7, 0xff3b4a],
    ].forEach(([z, color]) => {
      const led = createSMDPart(1.6, 0.8, 0.6, new THREE.MeshBasicMaterial({ color }), solderMat);
      led.rotation.y = Math.PI / 2;
      led.position.set(u(-11.7), boardTopY, u(z));
      pcbGroup.add(led);
    });

    // Passives: x, z, length, width, capacitor?, turned along z?
    const passives: [number, number, number, number, boolean, boolean][] = [
      [-11.2, -7.8, 2.0, 1.25, true, true],
      [-11.4, -11.0, 1.6, 0.8, false, true],
      [-1.9, 3.4, 2.0, 1.25, true, false],
      [3.9, -0.2, 2.0, 1.25, true, false],
      [-3.4, -0.2, 1.6, 0.8, true, false],
      [-6.0, 6.4, 1.6, 0.8, true, false],
      [4.6, 6.4, 1.6, 0.8, true, false],
      [-9.4, 5.8, 1.6, 0.8, false, true],
      [-9.4, 1.8, 1.6, 0.8, false, true],
      [4.6, 1.4, 1.6, 0.8, false, true],
      [6.0, 1.4, 1.6, 0.8, false, true],
      [-5.6, 9.4, 1.6, 0.8, false, true],
      [5.6, 9.4, 1.6, 0.8, false, true],
      [-8.0, -0.4, 1.6, 0.8, false, false],
      [8.4, 0.4, 1.6, 0.8, false, true],
      [3.6, 3.6, 1.6, 0.8, true, false],
      [-2.6, 8.2, 1.0, 0.5, true, true],
    ];
    passives.forEach(([x, z, l, w, isCap, alongZ]) => {
      const part = createSMDPart(l, w, isCap ? 0.9 : 0.5, isCap ? capMat : resMat, solderMat);
      part.position.set(u(x), boardTopY, u(z));
      if (alongZ) part.rotation.y = Math.PI / 2;
      pcbGroup.add(part);
    });

    // Battery pads with solder.
    [
      [6.8, 3.6],
      [6.8, 6.0],
    ].forEach(([x, z]) => {
      const pad = new THREE.Mesh(new THREE.CylinderGeometry(u(0.95), u(0.95), u(0.08), 20), solderMat);
      pad.position.set(u(x), boardTopY + u(0.04), u(z));
      const blob = new THREE.Mesh(new THREE.SphereGeometry(u(0.8), 16, 10), solderMat);
      blob.scale.y = 0.55;
      blob.position.set(u(x), boardTopY + u(0.2), u(z));
      pcbGroup.add(pad, blob);
    });
    rootGroup.add(pcbGroup);

    /* ------------------------------ MAX30102 ------------------------------ */
    // Built with the optics on +y; the group is flipped so they face the window.
    const sensorGroup = new THREE.Group();
    const sensorPcb = new THREE.Mesh(
      roundedPlate(SENSOR.w, SENSOR.d, SENSOR.t, 0.8, 0.1),
      new THREE.MeshPhysicalMaterial({ color: 0x0b0d12, roughness: 0.26, metalness: 0.2, clearcoat: 0.7 })
    );
    sensorPcb.position.y = -u(SENSOR.t / 2);
    sensorPcb.castShadow = true;
    sensorGroup.add(sensorPcb);
    const sTop = u(SENSOR.t / 2);

    const throughHole = (x: number, z: number) => {
      const ring = new THREE.Mesh(new THREE.CylinderGeometry(u(0.62), u(0.62), u(SENSOR.t + 0.1), 20), goldMat);
      ring.position.set(u(x), 0, u(z));
      const hole = new THREE.Mesh(new THREE.CylinderGeometry(u(0.36), u(0.36), u(SENSOR.t + 0.2), 16), holeMat);
      hole.position.set(u(x), 0, u(z));
      sensorGroup.add(ring, hole);
    };
    for (let i = 0; i < 7; i++) throughHole(-5.4 + i * 1.8, -6.1);
    for (let i = 0; i < 5; i++) throughHole(-3.6 + i * 1.8, 6.1);
    [-7.3, 7.3].forEach((x) => {
      const slot = new THREE.Mesh(new THREE.BoxGeometry(u(1.0), u(SENSOR.t + 0.1), u(9.6)), goldMat);
      slot.position.set(u(x), 0, 0);
      const slotHole = new THREE.Mesh(new THREE.BoxGeometry(u(0.45), u(SENSOR.t + 0.2), u(8.8)), holeMat);
      slotHole.position.set(u(x), 0, 0);
      sensorGroup.add(slot, slotHole);
    });

    // Optical side: the MAX30102 package with the red / IR LEDs and the photodiode.
    const maxBody = new THREE.Mesh(
      new THREE.BoxGeometry(u(5.6), u(1.4), u(3.3)),
      new THREE.MeshStandardMaterial({ color: 0x1c1f26, roughness: 0.26, metalness: 0.4 })
    );
    maxBody.position.y = sTop + u(0.7);
    sensorGroup.add(maxBody);
    const wellMat = new THREE.MeshBasicMaterial({ color: 0x050609 });
    const emitterWell = new THREE.Mesh(new THREE.BoxGeometry(u(1.9), u(0.06), u(2.5)), wellMat);
    emitterWell.position.set(u(-1.3), sTop + u(1.41), 0);
    const detectorWell = new THREE.Mesh(new THREE.BoxGeometry(u(2.3), u(0.06), u(2.5)), wellMat);
    detectorWell.position.set(u(1.2), sTop + u(1.41), 0);
    const redDie = new THREE.Mesh(
      new THREE.BoxGeometry(u(0.7), u(0.08), u(0.7)),
      new THREE.MeshBasicMaterial({ color: 0xff1e42 })
    );
    redDie.position.set(u(-1.3), sTop + u(1.46), u(-0.6));
    const irDie = new THREE.Mesh(
      new THREE.BoxGeometry(u(0.7), u(0.08), u(0.7)),
      new THREE.MeshBasicMaterial({ color: 0x8b2a3a })
    );
    irDie.position.set(u(-1.3), sTop + u(1.46), u(0.6));
    const photodiode = new THREE.Mesh(
      new THREE.BoxGeometry(u(1.7), u(0.08), u(2.0)),
      new THREE.MeshPhysicalMaterial({ color: 0x0b5d8f, metalness: 0.9, roughness: 0.1, clearcoat: 1 })
    );
    photodiode.position.set(u(1.2), sTop + u(1.46), 0);
    const glass = new THREE.Mesh(
      new THREE.BoxGeometry(u(5.4), u(0.1), u(3.1)),
      new THREE.MeshPhysicalMaterial({
        color: 0xffffff,
        transparent: true,
        opacity: 0.25,
        roughness: 0.05,
        metalness: 0.1,
        clearcoat: 1,
      })
    );
    glass.position.y = sTop + u(1.52);
    sensorGroup.add(emitterWell, detectorWell, redDie, irDie, photodiode, glass);

    // 1.8 V and 3.3 V regulators and passives around the sensor, as on the module.
    [-4.9, 4.9].forEach((x) => {
      const reg = createIC(2.9, 1.6, 1.0, 3, 2, icMat, solderMat, dotMat);
      reg.rotation.y = Math.PI / 2;
      reg.position.set(u(x), sTop, u(0.4));
      sensorGroup.add(reg);
    });
    const sensorParts: [number, number, boolean, boolean][] = [
      [-4.6, -3.3, true, false],
      [-2.4, -3.5, false, true],
      [2.4, -3.5, true, true],
      [4.6, -3.3, false, false],
      [-4.6, 3.6, false, false],
      [-2.2, 3.7, true, true],
      [2.2, 3.7, false, true],
      [4.6, 3.6, true, false],
    ];
    sensorParts.forEach(([x, z, isCap, alongZ]) => {
      const part = createSMDPart(1.6, 0.8, 0.6, isCap ? capMat : resMat, solderMat);
      part.position.set(u(x), sTop, u(z));
      if (alongZ) part.rotation.y = Math.PI / 2;
      sensorGroup.add(part);
    });

    // Header pins on the back side, towards the main board (VIN, SDA, SCL, GND).
    [-5.4, -3.6, -1.8, 5.4].forEach((x) => {
      const pin = new THREE.Mesh(new THREE.BoxGeometry(u(0.64), u(1.6), u(0.64)), goldMat);
      pin.position.set(u(x), -sTop - u(0.8), u(-6.1));
      sensorGroup.add(pin);
    });

    const sensorGlow = new THREE.PointLight(0xff1744, 0, 3.2);
    sensorGlow.position.set(u(-1.3), sTop + u(3.0), 0);
    sensorGroup.add(sensorGlow);
    rootGroup.add(sensorGroup);

    /* ------------------------------ base plate + strap ------------------------------ */
    const bottomCaseGroup = new THREE.Group();
    const basePlate = new THREE.Mesh(
      roundedPlate(CASE.size, CASE.size, CASE.baseTop - CASE.baseBottom, CASE.radius, 0.3, [WINDOW]),
      baseMat
    );
    basePlate.position.y = -u((CASE.baseTop - CASE.baseBottom) / 2);
    basePlate.castShadow = true;
    bottomCaseGroup.add(basePlate);

    const strapGroup = new THREE.Group();
    const strapWidth = u(22);
    const strapT = u(2.4);
    const strapY = -u((CASE.baseTop - CASE.baseBottom) / 2) - strapT / 2 - 0.004;
    const rightProfile = [
      [1.25, 0], [1.75, -0.02], [2.2, -0.17], [2.52, -0.56], [2.66, -1.09],
      [2.6, -1.69], [2.3, -2.24], [1.8, -2.62], [1.1, -2.84], [0.3, -2.92],
    ].map(([x, y]) => new THREE.Vector2(x, strapY + y));
    const leftProfile = [
      [-1.25, 0], [-1.75, -0.02], [-2.2, -0.17], [-2.52, -0.56], [-2.66, -1.09],
      [-2.6, -1.69], [-2.3, -2.24], [-1.8, -2.62], [-1.1, -2.86], [-0.3, -3.03],
      [0.5, -3.12], [1.3, -3.08],
    ].map(([x, y]) => new THREE.Vector2(x, strapY + y));
    const rightStrap = createStrapRibbon(rightProfile, strapWidth, strapT);
    const leftStrap = createStrapRibbon(leftProfile, strapWidth, strapT);
    strapGroup.add(new THREE.Mesh(rightStrap.geometry, strapMat), new THREE.Mesh(leftStrap.geometry, strapMat));

    // Adjustment holes through the tail, and the steel pin sitting in one of them.
    const holeDisc = new THREE.CylinderGeometry(u(0.95), u(0.95), u(0.06), 20);
    const holeCentres: THREE.Vector2[] = [];
    for (let k = 0; k < 7; k++) {
      const tt = 0.6 + k * 0.058;
      const p = leftStrap.curve.getPointAt(tt);
      const tan = leftStrap.curve.getTangentAt(tt);
      const nrm = new THREE.Vector2(-tan.y, tan.x);
      holeCentres.push(p);
      [1, -1].forEach((side) => {
        const disc = new THREE.Mesh(holeDisc, holeMat);
        disc.position.set(
          p.x + nrm.x * (strapT / 2 + 0.004) * side,
          p.y + nrm.y * (strapT / 2 + 0.004) * side,
          0
        );
        disc.rotation.z = Math.atan2(nrm.y, nrm.x) - Math.PI / 2;
        strapGroup.add(disc);
      });
    }
    const pinAt = holeCentres.reduce((best, p) => (Math.abs(p.x - 0.55) < Math.abs(best.x - 0.55) ? p : best));
    const pinShaft = new THREE.Mesh(new THREE.CylinderGeometry(u(0.7), u(0.7), strapT * 2.2, 18), chromeMat);
    pinShaft.position.set(pinAt.x, pinAt.y + strapT * 0.35, 0);
    const pinHead = new THREE.Mesh(new THREE.CylinderGeometry(u(1.5), u(1.5), u(0.5), 24), chromeMat);
    pinHead.position.set(pinAt.x, pinAt.y - strapT * 0.62, 0);
    strapGroup.add(pinShaft, pinHead);
    bottomCaseGroup.add(strapGroup);
    rootGroup.add(bottomCaseGroup);

    /* ------------------------------ fewer draw calls, own materials ------------------------------ */
    [topCoverGroup, batteryGroup, pcbGroup, sensorGroup, strapGroup].forEach(mergeStaticMeshes);
    // Case parts draw after the electronics so they can be faded over them.
    [topCoverGroup, basePlate, strapGroup].forEach((g) =>
      g.traverse((obj) => {
        obj.renderOrder = 2;
      })
    );
    const coverMats = isolateMaterials(topCoverGroup);
    const baseMats = isolateMaterials(basePlate);
    const strapMats = isolateMaterials(strapGroup);
    const batteryMats = isolateMaterials(batteryGroup);
    const pcbMats = isolateMaterials(pcbGroup);
    const sensorMats = isolateMaterials(sensorGroup);
    // The originals were only templates for the clones above.
    [
      caseMat, facetMat, baseMat, strapMat, holeMat, chromeMat, solderMat, goldMat,
      icMat, dotMat, capMat, resMat, foilMat, tactBodyMat, actuatorMat, wellMat,
    ].forEach((m) => m.dispose());

    // Assembled positions (scene units).
    const HOME = {
      battery: new THREE.Vector3(0, u(BATTERY.y), u(BATTERY.z)),
      pcb: new THREE.Vector3(0, u(BOARD.y), u(BOARD.z)),
      sensor: new THREE.Vector3(0, u(SENSOR.y), 0),
      base: new THREE.Vector3(0, u(BASE_CENTER_Y), 0),
    };

    /* ------------------------------ interaction ------------------------------ */
    let isDragging = false;
    let prevX = 0;
    let prevY = 0;
    let userRotY = 0;
    let userRotX = 0;

    const onPointerDown = (e: PointerEvent) => {
      isDragging = true;
      prevX = e.clientX;
      prevY = e.clientY;
    };
    const onPointerMove = (e: PointerEvent) => {
      if (!isDragging) return;
      userRotY += (e.clientX - prevX) * 0.008;
      userRotX = Math.max(-0.55, Math.min(0.55, userRotX + (e.clientY - prevY) * 0.006));
      prevX = e.clientX;
      prevY = e.clientY;
    };
    const onPointerUp = () => {
      isDragging = false;
    };

    const domElem = renderer.domElement;
    domElem.addEventListener('pointerdown', onPointerDown);
    window.addEventListener('pointermove', onPointerMove);
    window.addEventListener('pointerup', onPointerUp);

    /* ------------------------------ animation ------------------------------ */
    const timer = new THREE.Timer();
    timer.connect(document);
    let animFrameId = 0;
    let running = false;

    const renderFrame = (timestamp?: number) => {
      timer.update(timestamp);
      const elapsed = timer.getElapsed();
      const p = smoothScrollRef.current.value;
      const xray = xrayModeRef.current;
      const xrayClosed = xray && p < 0.15;

      batteryGroup.scale.setScalar(sampleKeyframes([1, 0.95, 1.1, 0.85, 0.8], p));
      pcbGroup.scale.setScalar(sampleKeyframes([1, 0.95, 0.82, 1.0, 0.8], p));
      sensorGroup.scale.setScalar(sampleKeyframes([1, 0.95, 0.85, 0.85, 1.5], p));

      topCoverGroup.position.set(
        0,
        sampleKeyframes([0, 2.3, 3.8, 4.0, 4.0], p),
        sampleKeyframes([0, -0.2, -1.5, -1.8, -1.8], p)
      );
      batteryGroup.position.set(
        0,
        HOME.battery.y + sampleKeyframes([0, 1.15, -0.25, 2.9, 3.1], p),
        HOME.battery.z + sampleKeyframes([0, 0, 0, -1.5, -1.6], p)
      );
      pcbGroup.position.set(
        0,
        HOME.pcb.y + sampleKeyframes([0, 0.2, -1.6, 0.2, 2.6], p),
        HOME.pcb.z + sampleKeyframes([0, 0.05, -1.1, 0.0, -1.7], p)
      );
      sensorGroup.position.set(
        0,
        HOME.sensor.y + sampleKeyframes([0, -0.6, -2.1, -1.6, 0.45], p),
        HOME.sensor.z + sampleKeyframes([0, 0.15, -1.0, -0.9, 0], p)
      );
      sensorGroup.rotation.x = sampleKeyframes([Math.PI, Math.PI, Math.PI, Math.PI, 0], p);
      bottomCaseGroup.position.set(
        0,
        HOME.base.y + sampleKeyframes([0, -1.45, -3.1, -3.1, -2.9], p),
        sampleKeyframes([0, -0.1, -1.2, -1.2, -1.1], p)
      );

      const minGhost = xray ? 0.16 : 0;
      const caseAlpha = xrayClosed ? 0.22 : Math.max(minGhost, sampleKeyframes([1, 1, 0, 0, 0], p));
      const strapAlpha = xrayClosed ? 0.22 : Math.max(minGhost * 0.5, sampleKeyframes([1, 0, 0, 0, 0], p));
      const batAlpha = xrayClosed ? 1 : Math.max(minGhost, sampleKeyframes([1, 1, 1, 0, 0], p));
      const pcbAlpha = xrayClosed ? 1 : Math.max(minGhost, sampleKeyframes([1, 1, 0, 1, 0], p));
      const senAlpha = xrayClosed ? 1 : Math.max(minGhost, sampleKeyframes([1, 1, 0, 0, 1], p));

      setAlpha(coverMats, caseAlpha);
      setAlpha(baseMats, caseAlpha);
      setAlpha(strapMats, strapAlpha);
      setAlpha(batteryMats, batAlpha);
      setAlpha(pcbMats, pcbAlpha);
      setAlpha(sensorMats, senAlpha);
      topCoverGroup.visible = caseAlpha > 0.01;
      basePlate.visible = caseAlpha > 0.01;
      strapGroup.visible = strapAlpha > 0.01;
      batteryGroup.visible = batAlpha > 0.01;
      pcbGroup.visible = pcbAlpha > 0.01;
      sensorGroup.visible = senAlpha > 0.01;

      const camY = sampleKeyframes([8.0, 5.7, 3.6, 3.6, 3.0], p);
      const camZ = sampleKeyframes([13.8, 15.2, 7.6, 7.0, 6.2], p);
      const lookY = sampleKeyframes([-1.05, 0.95, 0.1, 0.1, 0.05], p);
      camera.position.set(0, lookY + (camY - lookY) * fit, camZ * fit);
      camera.lookAt(0, lookY, 0);

      const sway = reduceMotion ? 0 : Math.sin(elapsed * 0.45) * 0.06;
      const baseRotX = sampleKeyframes([0.36, 0.3, 0.55, 0.62, 0.58], p);
      const baseRotY = sampleKeyframes([-0.55, 0.4, -0.25, 0.12, -0.2], p) + sway;
      rootGroup.rotation.x = THREE.MathUtils.lerp(rootGroup.rotation.x, baseRotX + userRotX, 0.08);
      rootGroup.rotation.y = THREE.MathUtils.lerp(rootGroup.rotation.y, baseRotY + userRotY, 0.08);

      const heartBeat = reduceMotion ? 0.5 : Math.pow(Math.sin(elapsed * 3.6), 4);
      const glowStage = sampleKeyframes([0, 0.25, 0, 0, 1], p);
      sensorGlow.intensity = (1.6 + heartBeat * 2.2) * glowStage * senAlpha;

      renderer.render(scene, camera);
    };

    const loop = (timestamp: number) => {
      if (!running) return;
      animFrameId = requestAnimationFrame(loop);
      renderFrame(timestamp);
    };
    const start = () => {
      if (running) return;
      running = true;
      animFrameId = requestAnimationFrame(loop);
    };
    const stop = () => {
      running = false;
      cancelAnimationFrame(animFrameId);
    };

    // Only animate while the section is on screen.
    let observer: IntersectionObserver | null = null;
    if (typeof IntersectionObserver === 'function') {
      observer = new IntersectionObserver(
        (entries) => (entries.some((e) => e.isIntersecting) ? start() : stop()),
        { rootMargin: '200px 0px' }
      );
      observer.observe(mount);
    } else {
      start();
    }
    renderFrame();

    const handleResize = () => {
      updateCameraOffset();
      renderer.setSize(mount.clientWidth, mount.clientHeight);
      if (!running) renderFrame();
    };
    window.addEventListener('resize', handleResize);

    return () => {
      stop();
      observer?.disconnect();
      timer.dispose();
      domElem.removeEventListener('pointerdown', onPointerDown);
      window.removeEventListener('pointermove', onPointerMove);
      window.removeEventListener('pointerup', onPointerUp);
      window.removeEventListener('resize', handleResize);
      disposeScene(scene);
      printLines.dispose();
      envTarget.dispose();
      renderer.dispose();
      renderer.forceContextLoss();
      if (domElem.parentNode === mount) mount.removeChild(domElem);
    };
  }, []);

  const currentPart = t.parts[activeStage];

  const jumpToStage = (index: number) => {
    if (!sectionRef.current) return;
    const rect = sectionRef.current.getBoundingClientRect();
    const absoluteTop = window.scrollY + rect.top;
    const scrollableDistance = sectionRef.current.offsetHeight - window.innerHeight;
    const targetProgress = index / 4;
    window.scrollTo({
      top: absoluteTop + scrollableDistance * targetProgress,
      behavior: 'smooth',
    });
  };

  return (
    <section ref={sectionRef} className="suguard-3d-fullbleed" id="hardware-3d">
      <div className="suguard-3d-sticky">
        <div ref={canvasWrapperRef} className="suguard-3d-canvas-full" />

        <div className="suguard-3d-topbar container">
          <div className="suguard-3d-brand-head">
            <span className="suguard-3d-kicker">{t.headerTag}</span>
            <h2 className="suguard-3d-headline">{t.headerTitle}</h2>
          </div>

          <div className="suguard-3d-nav-steps">
            {t.parts.map((part, idx) => (
              <button
                key={part.id}
                type="button"
                onClick={() => jumpToStage(idx)}
                className={`suguard-step-btn ${activeStage === idx ? 'active' : ''}`}
              >
                <span
                  className="step-btn-num"
                  style={activeStage === idx ? { color: part.color } : undefined}
                >
                  {part.num}
                </span>
                <span className="step-btn-name">{part.shortName}</span>
                {activeStage === idx && (
                  <span className="step-btn-bar" style={{ background: part.color }} />
                )}
              </button>
            ))}
          </div>
        </div>

        <div className="suguard-3d-editorial-wrap container">
          <div ref={textContentRef} className="suguard-editorial-content">
            <div className="editorial-index-row gsap-reveal-item">
              <span className="editorial-index-num" style={{ color: currentPart.color }}>
                {currentPart.num}
              </span>
              <span className="editorial-index-line" style={{ background: currentPart.color }} />
              <span className="editorial-overline" style={{ color: currentPart.color }}>
                {currentPart.overline}
              </span>
            </div>

            <h3 className="editorial-title gsap-reveal-item">{currentPart.title}</h3>

            <p className="editorial-subtitle gsap-reveal-item">{currentPart.subtitle}</p>

            <p className="editorial-description gsap-reveal-item">{currentPart.description}</p>

            <div className="editorial-pins-list gsap-reveal-item">
              {currentPart.pins.map((pin, idx) => (
                <div key={idx} className="editorial-pin-item">
                  <span
                    className="editorial-pin-dot"
                    style={{
                      background: currentPart.color,
                      boxShadow: `0 0 10px ${currentPart.color}`,
                    }}
                  />
                  <div>
                    <div className="editorial-pin-title">{pin.title}</div>
                    <div className="editorial-pin-sub">{pin.sub}</div>
                  </div>
                </div>
              ))}
            </div>

            <div className="editorial-metrics-row gsap-reveal-item">
              {currentPart.specs.map((spec, i) => (
                <div key={i} className="editorial-metric-item">
                  <div
                    className="editorial-metric-value"
                    style={i === 0 ? { color: currentPart.color } : undefined}
                  >
                    {spec.value}
                  </div>
                  <div className="editorial-metric-label">{spec.label}</div>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="suguard-3d-bottombar container">
          <button
            type="button"
            onClick={() => setXrayMode(!xrayMode)}
            className={`suguard-xray-pill ${xrayMode ? 'active' : ''}`}
          >
            <span className="xray-dot" />
            {t.xrayLabel}
          </button>

          <div className="suguard-drag-hint">{t.dragHint}</div>
        </div>
      </div>
    </section>
  );
};
