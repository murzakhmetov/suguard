import React, { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import gsap from 'gsap';
import { type Language } from './translations';
import modelUrl from './assets/models/suguard-bracelet.glb?url';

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
    modelLoading: string;
    modelError: string;
    modelRetry: string;
    modelUnsupported: string;
    modelLabel: string;
    rotateLeft: string;
    rotateRight: string;
    parts: PartInfo[];
  }
> = {
  ru: {
    headerTag: 'ИНЖЕНЕРНАЯ АРХИТЕКТУРА SUGUARD',
    headerTitle: 'Создан для точности.',
    dragHint: 'Потяните, чтобы повернуть на 360°',
    xrayLabel: 'Показать все слои (Рентген)',
    modelLoading: 'Загружаем 3D-модель…',
    modelError: 'Не удалось загрузить 3D-модель.',
    modelRetry: 'Повторить',
    modelUnsupported: 'Интерактивная 3D-модель недоступна в этом браузере.',
    modelLabel: 'Интерактивная 3D-модель браслета SuGuard',
    rotateLeft: 'Повернуть влево',
    rotateRight: 'Повернуть вправо',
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
          { title: 'Контакты VIN, SDA, SCL, INT, GND', sub: 'Подключение к основной плате' },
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
    modelLoading: 'Loading the 3D model…',
    modelError: 'The 3D model could not be loaded.',
    modelRetry: 'Retry',
    modelUnsupported: 'The interactive 3D model is not available in this browser.',
    modelLabel: 'Interactive 3D model of the SuGuard bracelet',
    rotateLeft: 'Rotate left',
    rotateRight: 'Rotate right',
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
          { title: 'VIN, SDA, SCL, INT, GND pads', sub: 'Link to the main board' },
        ],
        color: '#f43f5e',
      },
    ],
  },
  kk: {
    headerTag: 'SUGUARD ИНЖЕНЕРЛІК АРХИТЕКТУРАСЫ',
    headerTitle: 'Дәлдік үшін жасалған.',
    dragHint: '360° айналдыру үшін сүйреңіз',
    xrayLabel: 'Барлық қабаттар (Рентген)',
    modelLoading: '3D-модель жүктелуде…',
    modelError: '3D-модельді жүктеу мүмкін болмады.',
    modelRetry: 'Қайталау',
    modelUnsupported: 'Интерактивті 3D-модель бұл браузерде қолжетімсіз.',
    modelLabel: 'SuGuard білезігінің интерактивті 3D-моделі',
    rotateLeft: 'Солға бұру',
    rotateRight: 'Оңға бұру',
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
          { title: 'VIN, SDA, SCL, INT, GND алаңдары', sub: 'Негізгі платаға қосылу' },
        ],
        color: '#f43f5e',
      },
    ],
  },
};

/* -------------------------------------------------------------------------- */
/* Model                                                                       */
/* -------------------------------------------------------------------------- */

/**
 * The bracelet is modelled in Blender from the measured hardware (scripts in `blender/`)
 * and exported as one glTF in millimetres. It holds a pivot node per part (`part_cover`,
 * `part_base`, `part_strap`, `part_battery`, `part_pcb`, `part_sensor`), each modelled
 * around the origin of the matching group below, so the scroll animation moves whole parts.
 * The file is imported as an asset (src/assets/models/), so its URL carries a content hash
 * and can be cached for good.
 *
 * Case coordinates: origin in the middle of the case, +y up (away from the wrist), +z
 * towards the side face with the USB-C port, the strap runs along ±x.
 */
const MODEL_URL: string = modelUrl;

/**
 * Narrow screens: the camera lifts the model into the upper part of the frame, above the
 * text. A poster still must switch with this same media query to match the canvas (the
 * canvas width leaves out the scrollbar, a media query does not).
 */
const NARROW_QUERY = '(max-width: 1024px)';

/** Scene units per millimetre (1 unit = 12.5 mm). */
const MM = 0.08;
const u = (mm: number) => mm * MM;

/** Assembled positions of the moving parts, in millimetres (replaced by the GLB pivots on load). */
const HOME_MM = {
  battery: [0, 3.95, -0.5],
  pcb: [0, -2.5, 3.0],
  sensor: [0, -5.0, 0],
  base: [0, -6.15, 0],
} as const;

/** Half the thickness of the MAX30102 breakout, whose optics face the base plate window. */
const SENSOR_HALF_T = 0.4;

function sampleKeyframes(values: number[], tNorm: number): number {
  const n = values.length - 1;
  const scaled = THREE.MathUtils.clamp(tNorm, 0, 1) * n;
  const idx = Math.min(Math.floor(scaled), n - 1);
  const frac = scaled - idx;
  const smooth = frac * frac * (3 - 2 * frac);
  return THREE.MathUtils.lerp(values[idx], values[idx + 1], smooth);
}

/** A dark studio with a soft top light and teal / blue accents, for reflections. */
function createDarkStudioEnvMap(renderer: THREE.WebGLRenderer): THREE.WebGLRenderTarget {
  const canvas = document.createElement('canvas');
  canvas.width = 1024;
  canvas.height = 512;
  const ctx = canvas.getContext('2d')!;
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

/* -------------------------------------------------------------------------- */
/* Material fading and cleanup                                                 */
/* -------------------------------------------------------------------------- */

/** A part of the bracelet that moves and fades on its own. */
interface Layer {
  group: THREE.Group;
  /** The layer's own material copies, so it fades on its own. */
  mats: THREE.Material[];
  meshes: THREE.Mesh[];
}

function materialsOf(mesh: THREE.Mesh): THREE.Material[] {
  return Array.isArray(mesh.material) ? mesh.material : [mesh.material];
}

function texturesOf(materials: Iterable<THREE.Material>): THREE.Texture[] {
  const textures = new Set<THREE.Texture>();
  for (const m of materials) {
    Object.values(m).forEach((v) => {
      if (v instanceof THREE.Texture) textures.add(v);
    });
  }
  return [...textures];
}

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

/**
 * The GPU keeps its own copy of every image, so each decoded bitmap is closed once it is
 * uploaded (about 70 MiB of RAM). Nothing uploads these textures again: after a context loss
 * the whole model is loaded anew. A bitmap shared by several textures waits for all of them.
 */
function closeImagesAfterUpload(textures: THREE.Texture[]): void {
  const users = new Map<THREE.Texture['source'], number>();
  textures.forEach((t) => users.set(t.source, (users.get(t.source) ?? 0) + 1));
  textures.forEach((t) => {
    t.onUpdate = () => {
      const left = (users.get(t.source) ?? 1) - 1;
      users.set(t.source, left);
      if (left === 0) (t.image as { close?: () => void } | null)?.close?.();
    };
  });
}

function disposeObject(root: THREE.Object3D): void {
  const materials = new Set<THREE.Material>();
  root.traverse((obj) => {
    const mesh = obj as THREE.Mesh;
    if (mesh.geometry) mesh.geometry.dispose();
    if (mesh.material) materialsOf(mesh).forEach((m) => materials.add(m));
  });
  const textures = texturesOf(materials);
  materials.forEach((m) => m.dispose());
  textures.forEach((t) => t.dispose());
}

/** Runs `fn` in an idle period at least `delay` ms from now; returns a function that cancels it. */
function runWhenIdle(fn: () => void, delay: number): () => void {
  let idleId = 0;
  const timeoutId = window.setTimeout(() => {
    if (typeof requestIdleCallback === 'function') idleId = requestIdleCallback(fn, { timeout: 500 });
    else fn();
  }, delay);
  return () => {
    window.clearTimeout(timeoutId);
    if (idleId) cancelIdleCallback(idleId);
  };
}

/** Runs `fn` as a task of its own as soon as possible; returns a function that cancels it. */
function runSoon(fn: () => void): () => void {
  const timeoutId = window.setTimeout(fn, 0);
  return () => window.clearTimeout(timeoutId);
}

type ModelState = 'idle' | 'loading' | 'ready' | 'error' | 'unsupported';

/** The section's id: links to it (`#hardware-3d`) start the model download when clicked. */
const SECTION_ID = 'hardware-3d';

interface Bracelet3DShowcaseProps {
  lang: Language;
  /**
   * Called with true while the model is loading for a reader who waits for it (at the section,
   * or on the way there after a click on a link to it), and with false once that is over. The
   * page can hold back other large downloads meanwhile.
   */
  onWaitingChange?: (waiting: boolean) => void;
}

export const Bracelet3DShowcase: React.FC<Bracelet3DShowcaseProps> = ({ lang, onWaitingChange }) => {
  const sectionRef = useRef<HTMLDivElement>(null);
  const canvasWrapperRef = useRef<HTMLDivElement>(null);
  const textContentRef = useRef<HTMLDivElement>(null);

  const [activeStage, setActiveStage] = useState<number>(0);
  const [xrayMode, setXrayMode] = useState<boolean>(false);
  const [modelState, setModelState] = useState<ModelState>('idle');
  // Bumped when a lost WebGL context comes back: the effect then builds everything anew.
  const [glGeneration, setGlGeneration] = useState<number>(0);
  // Set by the effect: reload after an error, and rotate like the arrow keys (once ready).
  const retryRef = useRef<() => void>(() => {});
  const rotateByRef = useRef<(rad: number) => void>(() => {});

  const smoothScrollRef = useRef<{ value: number }>({ value: 0 });
  const activeStageRef = useRef<number>(0);
  const xrayModeRef = useRef<boolean>(false);
  // The latest callback, so that the three.js effect does not depend on it.
  const onWaitingChangeRef = useRef(onWaitingChange);

  const t = contentByLang[lang];

  useEffect(() => {
    xrayModeRef.current = xrayMode;
  }, [xrayMode]);

  useEffect(() => {
    onWaitingChangeRef.current = onWaitingChange;
  }, [onWaitingChange]);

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
    const narrowQuery = window.matchMedia(NARROW_QUERY);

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
      if (!narrowQuery.matches) {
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

    // Whether the reader is at the section (at least half of the stage on screen), and whether
    // a click on a link to it is taking them there.
    let atStage = false;
    let heading = false;
    let state: ModelState = 'idle';
    // Reported through onWaitingChange: the page holds back its video downloads meanwhile, so
    // that they do not share the network with the model.
    let waiting = false;
    const updateWaiting = () => {
      const next = (atStage || heading) && state === 'loading';
      if (next === waiting) return;
      waiting = next;
      onWaitingChangeRef.current?.(next);
    };

    const setState = (next: ModelState) => {
      state = next;
      mount.dataset.model = next;
      setModelState(next);
      updateWaiting();
    };

    // Create the context here: without WebGL 2, three.js logs a console error before it throws.
    const canvas = document.createElement('canvas');
    const context = canvas.getContext('webgl2', {
      antialias: true,
      alpha: true,
      powerPreference: 'high-performance',
    });
    let renderer: THREE.WebGLRenderer;
    try {
      if (!context) throw new Error('WebGL 2 is not available');
      renderer = new THREE.WebGLRenderer({ canvas, context, antialias: true, alpha: true });
    } catch {
      // No WebGL: the section keeps its text and shows the poster instead of the model.
      queueMicrotask(() => setState('unsupported'));
      return;
    }
    renderer.setSize(mount.clientWidth, mount.clientHeight);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.2;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFShadowMap;
    const domElem = renderer.domElement;
    // Fades in once the model is ready.
    domElem.style.opacity = '0';
    domElem.style.transition = 'opacity 0.6s ease';
    mount.appendChild(domElem);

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

    /* ------------------------------ part groups ------------------------------ */
    // One group per part; the scroll animation moves and fades the groups.
    const rootGroup = new THREE.Group();
    const topCoverGroup = new THREE.Group();
    const batteryGroup = new THREE.Group();
    const pcbGroup = new THREE.Group();
    // The MAX30102 is modelled optics up; the group flips it to face the window.
    const sensorGroup = new THREE.Group();
    const bottomCaseGroup = new THREE.Group();
    const basePlate = new THREE.Group();
    const strapGroup = new THREE.Group();
    // Case parts draw after the electronics so they can be faded over them.
    const caseParts = [topCoverGroup, basePlate, strapGroup];
    caseParts.forEach((g) => {
      g.renderOrder = 2;
    });
    bottomCaseGroup.add(basePlate, strapGroup);
    rootGroup.add(topCoverGroup, batteryGroup, pcbGroup, sensorGroup, bottomCaseGroup);
    scene.add(rootGroup);

    // Red glow of the LEDs, in the sensor's own frame (above the optics before the flip),
    // over the red LED die (LED_RED_WEB in blender/parts/sensor.py).
    const sensorGlow = new THREE.PointLight(0xff1744, 0, 3.2);
    sensorGlow.position.set(u(-0.36), u(SENSOR_HALF_T + 3.0), u(1.7));
    sensorGroup.add(sensorGlow);

    // Assembled positions (scene units).
    const HOME = {
      battery: new THREE.Vector3(...HOME_MM.battery).multiplyScalar(MM),
      pcb: new THREE.Vector3(...HOME_MM.pcb).multiplyScalar(MM),
      sensor: new THREE.Vector3(...HOME_MM.sensor).multiplyScalar(MM),
      base: new THREE.Vector3(...HOME_MM.base).multiplyScalar(MM),
    };

    // Filled in when the model arrives.
    const newLayer = (group: THREE.Group): Layer => ({ group, mats: [], meshes: [] });
    const layers = {
      cover: newLayer(topCoverGroup),
      base: newLayer(basePlate),
      strap: newLayer(strapGroup),
      battery: newLayer(batteryGroup),
      pcb: newLayer(pcbGroup),
      sensor: newLayer(sensorGroup),
    };
    const layerList: Layer[] = Object.values(layers);

    // Hides a layer's part, but never a light: the number of lights is part of every
    // shader's key, so hiding sensorGlow would recompile every material mid-scroll.
    const showLayer = (layer: Layer, visible: boolean) => {
      layer.group.children.forEach((c) => {
        if (!(c as THREE.Light).isLight) c.visible = visible;
      });
    };

    const fadeLayer = (layer: Layer, alpha: number) => {
      setAlpha(layer.mats, alpha);
      // Shadow maps ignore opacity: only a mostly opaque layer casts a shadow.
      const cast = alpha > 0.5;
      layer.meshes.forEach((m) => {
        m.castShadow = cast;
      });
      showLayer(layer, alpha > 0.01);
    };

    // Every object of the cover and the base with its own draw order; while the case is
    // closed it is drawn first (see renderFrame).
    let caseOrder: [THREE.Object3D, number][] = [];
    let caseFirst = false;

    const clearLayers = () => {
      caseOrder.forEach(([obj, order]) => {
        obj.renderOrder = order;
      });
      caseOrder = [];
      caseFirst = false;
      layerList.forEach((layer) => {
        layer.group.children
          .filter((c) => !(c as THREE.Light).isLight)
          .forEach((part) => {
            layer.group.remove(part);
            disposeObject(part);
          });
        layer.mats = [];
        layer.meshes = [];
      });
    };

    const attachModel = (model: THREE.Object3D) => {
      clearLayers();
      const anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
      const loaded = new Set<THREE.Material>();
      (Object.keys(layers) as (keyof typeof layers)[]).forEach((name) => {
        const { group } = layers[name];
        const part = model.getObjectByName(`part_${name}`);
        if (!part) {
          console.warn(`SuGuard: ${MODEL_URL} has no node part_${name}; that layer stays empty.`);
          return;
        }
        // The GLB pivots are the assembled positions (mm): use them instead of a hand-kept copy.
        if (name in HOME) HOME[name as keyof typeof HOME].copy(part.position).multiplyScalar(MM);
        // The strap shares the base plate's parent group, so it sits at the base pivot.
        if (name === 'strap' && part.position.clone().multiplyScalar(MM).distanceTo(HOME.base) > 1e-4) {
          console.warn('SuGuard: the part_strap pivot differs from part_base; the strap is misplaced.');
        }
        // The group already sits at the part's assembled position; the model is in mm.
        part.removeFromParent();
        part.position.set(0, 0, 0);
        part.quaternion.identity();
        part.scale.setScalar(MM);
        group.add(part);
        part.traverse((obj) => {
          obj.renderOrder = group.renderOrder;
          const mesh = obj as THREE.Mesh;
          if (!mesh.isMesh) return;
          mesh.castShadow = true;
          mesh.receiveShadow = true;
          materialsOf(mesh).forEach((m) => {
            loaded.add(m);
            // See-through bits (sensor glass, tape) draw after the solid parts of their layer.
            if (m.transparent) mesh.renderOrder = group.renderOrder + 1;
          });
        });
      });
      texturesOf(loaded).forEach((tex) => {
        tex.anisotropy = anisotropy;
      });
      layerList.forEach((layer) => {
        layer.mats = isolateMaterials(layer.group);
        layer.group.traverse((obj) => {
          if ((obj as THREE.Mesh).isMesh) layer.meshes.push(obj as THREE.Mesh);
        });
      });
      // The loaded materials were only templates for the copies above (which share
      // their textures).
      loaded.forEach((m) => m.dispose());
      // The LED dies show only their own light: reflections would light them up, and ACES
      // tone mapping would turn the red one peach.
      layerList.forEach((layer) =>
        layer.mats.forEach((m) => {
          if (m.name !== 'm_sensor_led_red' && m.name !== 'm_sensor_led_ir') return;
          (m as THREE.MeshStandardMaterial).envMapIntensity = 0;
          if (m.name === 'm_sensor_led_red') m.toneMapped = false;
        })
      );
      [topCoverGroup, basePlate].forEach((g) =>
        g.traverse((obj) => {
          caseOrder.push([obj, obj.renderOrder]);
        })
      );
    };

    let disposed = false;
    let contextLost = false;
    let loadStarted = false;
    let loadFailed = false;
    let modelReady = false;
    let onScreen = false;
    const abort = new AbortController();

    /* ------------------------------- warm-up -------------------------------- */
    // The first use of each texture and shader blocks the main thread (uploads and program
    // links, up to seconds on a slow phone). Do that work in short slices while the canvas is
    // still hidden, drawing into the canvas itself: a render target would link other programs
    // (its colour space and tone mapping are part of the shader key). The slices run in idle
    // time while the section is off screen. Once it is on screen (hurry), they follow each
    // other at once, still as separate tasks, so scrolling and input keep running in between.
    let warmUp: { hurry: () => void; cancel: () => void } | null = null;

    const startWarmUp = (done: () => void) => {
      const meshes = layerList.flatMap((layer) => layer.meshes);
      const textures = texturesOf(layerList.flatMap((layer) => layer.mats));
      closeImagesAfterUpload(textures);
      // One slice per material; slices whose program is already linked cost little.
      const byMaterial = new Map<THREE.Material, THREE.Mesh[]>();
      meshes.forEach((mesh) =>
        materialsOf(mesh).forEach((m) => {
          byMaterial.set(m, [...(byMaterial.get(m) ?? []), mesh]);
        })
      );
      const slices = [...byMaterial.values()];
      const parallel = renderer.extensions.has('KHR_parallel_shader_compile');
      let nextTexture = 0;
      let nextSlice = 0;
      let compiling = false;
      let urgent = onScreen;
      // The slice that is scheduled but has not run yet (none while the driver compiles).
      let pending: (() => void) | null = null;
      let cancelPending = () => {};
      // Schedules `fn` as the next slice: in idle time at least `delay` ms from now, or as
      // soon as possible once the section is on screen.
      const next = (fn: () => void, delay: number) => {
        pending = fn;
        const run = () => {
          pending = null;
          fn();
        };
        cancelPending = urgent ? runSoon(run) : runWhenIdle(run, delay);
      };

      // Draws only `subset` (all parts shown, nothing culled, everything casting shadows,
      // so the shadow-map programs link too) into one pixel of the hidden canvas.
      const draw = (subset: THREE.Mesh[]) => {
        const drawn = new Set(subset);
        const saved = meshes.map((m) => [m.visible, m.frustumCulled] as const);
        layerList.forEach((layer) => showLayer(layer, true));
        meshes.forEach((m) => {
          m.visible = m.visible && drawn.has(m);
          m.frustumCulled = false;
          m.castShadow = true;
        });
        renderer.setScissorTest(true);
        renderer.setScissor(0, 0, 1, 1);
        renderer.render(scene, camera);
        renderer.setScissorTest(false);
        meshes.forEach((m, i) => {
          [m.visible, m.frustumCulled] = saved[i];
        });
        // Layer visibility, alpha and castShadow are all set again by the next renderFrame.
      };

      const end = () => {
        warmUp = null;
        done();
      };

      const step = () => {
        if (nextTexture < textures.length) {
          // One or two uploads per idle slice; as many as fit in 50 ms once the section waits.
          const start = performance.now();
          let uploads = 0;
          do {
            renderer.initTexture(textures[nextTexture++]);
            uploads++;
          } while (
            nextTexture < textures.length &&
            (urgent || uploads < 2) &&
            performance.now() - start < (urgent ? 50 : 20)
          );
          next(step, 50);
        } else if (parallel) {
          // The driver links in its own threads; a last draw then links the shadow-map programs.
          if (compiling) return;
          compiling = true;
          renderer.compileAsync(scene, camera).then(() => {
            if (warmUp !== handle) return;
            next(() => {
              draw(meshes);
              end();
            }, 0);
          });
        } else {
          // Draw slices until one links a new program, then give the main thread back.
          const linked = renderer.info.programs?.length ?? 0;
          while (nextSlice < slices.length && (renderer.info.programs?.length ?? 0) === linked) {
            draw(slices[nextSlice++]);
          }
          if (nextSlice < slices.length) next(step, 150);
          else end();
        }
      };

      const handle = {
        hurry: () => {
          if (urgent) return;
          urgent = true;
          // While the driver compiles, its callback schedules the last slice.
          if (!pending) return;
          cancelPending();
          next(pending, 0);
        },
        cancel: () => {
          cancelPending();
          warmUp = null;
        },
      };
      warmUp = handle;
      next(step, 0);
    };

    const showModel = () => {
      modelReady = true;
      // The first frame shows the exact pose of this stage, with the sway at its start: the
      // same picture as a still rendered at this stage with reduced motion.
      snapPose = true;
      renderFrame();
      setState('ready');
      domElem.style.opacity = '1';
      if (onScreen) start();
    };

    const loadModel = () => {
      if (loadStarted || disposed || contextLost) return;
      loadStarted = true;
      loadFailed = false;
      setState('loading');
      Promise.all([
        import('three/addons/loaders/GLTFLoader.js'),
        import('three/addons/libs/meshopt_decoder.module.js'),
        // Download in parallel with the loader chunks, not after them.
        fetch(MODEL_URL, { signal: abort.signal }).then((res) => {
          if (!res.ok) throw new Error(`${MODEL_URL}: HTTP ${res.status}`);
          return res.arrayBuffer();
        }),
      ])
        .then(([{ GLTFLoader }, { MeshoptDecoder }, data]) => {
          if (disposed || contextLost) return null;
          const loader = new GLTFLoader();
          loader.setMeshoptDecoder(MeshoptDecoder);
          // Any file the model refers to resolves next to it.
          return loader.parseAsync(data, THREE.LoaderUtils.extractUrlBase(MODEL_URL));
        })
        .then((gltf) => {
          if (!gltf) return;
          if (disposed || contextLost) {
            disposeObject(gltf.scene);
            return;
          }
          attachModel(gltf.scene);
          startWarmUp(showModel);
        })
        .catch((err: unknown) => {
          if (disposed || contextLost) return; // aborted on unmount or context loss
          loadFailed = true;
          setState('error');
          console.warn('SuGuard: the 3D model could not be loaded.', err);
        });
    };

    /* ------------------------------ interaction ------------------------------ */
    let prevX = 0;
    let prevY = 0;
    let userRotY = 0;
    let userRotX = 0;

    // Vertical swipes scroll the page, horizontal ones rotate the model; pinch-zoom stays.
    domElem.style.touchAction = 'pan-y pinch-zoom';
    let dragId: number | null = null;
    const onPointerDown = (e: PointerEvent) => {
      if (!modelReady || !e.isPrimary || e.button !== 0) return;
      dragId = e.pointerId;
      prevX = e.clientX;
      prevY = e.clientY;
      try {
        domElem.setPointerCapture(e.pointerId);
      } catch {
        // A synthetic pointer has no active pointer to capture; the drag works without it.
      }
    };
    const onPointerMove = (e: PointerEvent) => {
      if (e.pointerId !== dragId) return;
      userRotY += (e.clientX - prevX) * 0.008;
      // A finger's vertical movement belongs to the page scroll.
      if (e.pointerType !== 'touch') {
        userRotX = Math.max(-0.55, Math.min(0.55, userRotX + (e.clientY - prevY) * 0.006));
      }
      prevX = e.clientX;
      prevY = e.clientY;
    };
    const onPointerEnd = (e: PointerEvent) => {
      if (e.pointerId === dragId) dragId = null;
    };

    domElem.addEventListener('pointerdown', onPointerDown);
    domElem.addEventListener('pointermove', onPointerMove);
    domElem.addEventListener('pointerup', onPointerEnd);
    domElem.addEventListener('pointercancel', onPointerEnd);
    domElem.addEventListener('lostpointercapture', onPointerEnd);

    // Rotation without dragging: the arrow keys on the focused model, and rotateByRef.
    const rotateBy = (rad: number) => {
      if (modelReady) userRotY += rad;
    };
    const onKeyDown = (e: KeyboardEvent) => {
      const step = e.key === 'ArrowLeft' ? -0.3 : e.key === 'ArrowRight' ? 0.3 : 0;
      if (!step || !modelReady) return;
      e.preventDefault();
      rotateBy(step);
    };
    mount.addEventListener('keydown', onKeyDown);

    rotateByRef.current = rotateBy;
    retryRef.current = () => {
      if (!loadFailed) return;
      loadStarted = false;
      loadModel();
    };

    /* ------------------------------ animation ------------------------------ */
    const timer = new THREE.Timer();
    timer.connect(document);
    let animFrameId = 0;
    let running = false;
    // Set for the model's first frame: no easing towards the pose, and the sway starts there.
    let snapPose = false;
    let swayStart = 0;

    const renderFrame = (timestamp?: number) => {
      timer.update(timestamp);
      if (snapPose) swayStart = timer.getElapsed();
      const elapsed = timer.getElapsed() - swayStart;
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

      fadeLayer(layers.cover, caseAlpha);
      fadeLayer(layers.base, caseAlpha);
      fadeLayer(layers.strap, strapAlpha);
      fadeLayer(layers.battery, batAlpha);
      fadeLayer(layers.pcb, pcbAlpha);
      fadeLayer(layers.sensor, senAlpha);

      // While the case is closed and opaque it is drawn first, so its depth hides the parts
      // inside and they are not shaded for nothing (every material is in the transparent
      // queue). The draw order is not part of a shader's key: nothing recompiles.
      const wantCaseFirst = caseAlpha >= 0.99 && !xray;
      if (wantCaseFirst !== caseFirst) {
        caseFirst = wantCaseFirst;
        caseOrder.forEach(([obj, order]) => {
          obj.renderOrder = caseFirst ? order - 5 : order;
        });
      }

      const camY = sampleKeyframes([8.0, 5.7, 3.6, 3.6, 3.0], p);
      const camZ = sampleKeyframes([13.8, 15.2, 7.6, 7.0, 6.2], p);
      const lookY = sampleKeyframes([-1.05, 0.95, 0.1, 0.1, 0.05], p);
      camera.position.set(0, lookY + (camY - lookY) * fit, camZ * fit);
      camera.lookAt(0, lookY, 0);

      const sway = reduceMotion ? 0 : Math.sin(elapsed * 0.45) * 0.06;
      const rotX = sampleKeyframes([0.36, 0.3, 0.55, 0.62, 0.58], p) + userRotX;
      const rotY = sampleKeyframes([-0.55, 0.4, -0.25, 0.12, -0.2], p) + sway + userRotY;
      if (snapPose) {
        rootGroup.rotation.x = rotX;
        rootGroup.rotation.y = rotY;
        snapPose = false;
      } else {
        // Eases 8% of the way per frame at 60 fps, at the same speed at any frame rate.
        const ease = 1 - Math.pow(0.92, Math.max(0, timer.getDelta()) * 60);
        rootGroup.rotation.x = THREE.MathUtils.lerp(rootGroup.rotation.x, rotX, ease);
        rootGroup.rotation.y = THREE.MathUtils.lerp(rootGroup.rotation.y, rotY, ease);
      }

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

    /* ----------------------------- context loss ----------------------------- */
    // Frees what this renderer holds on the GPU. Called once: on a context loss (when GL
    // calls are no-ops, so it logs nothing) or on unmount. Deleting pre-loss objects after a
    // restore would log 'INVALID_OPERATION: delete: object does not belong to this context'.
    let gpuReleased = false;
    const releaseGpu = () => {
      if (gpuReleased) return;
      gpuReleased = true;
      // three r186 shares one DFG LUT texture between all renderers and never removes this
      // renderer's 'dispose' listener from it, which keeps the whole renderer reachable.
      // Any material this renderer drew holds it.
      const lut = layerList
        .flatMap((layer) => layer.mats)
        .map((m) => (renderer.properties.get(m) as { uniforms?: { dfgLUT?: { value?: THREE.Texture | null } } }).uniforms?.dfgLUT?.value)
        .find((v): v is THREE.Texture => !!v);
      lut?.dispose();
      disposeObject(scene);
      envTarget.dispose();
      keyLight.shadow.dispose();
    };

    // A lost context takes every GPU resource with it, and the model's images were closed
    // after upload: once the context is back, the effect runs again and builds everything
    // anew (renderer, environment, model; the GLB then comes from the HTTP cache).
    const onContextLost = (e: Event) => {
      e.preventDefault(); // lets the browser restore the context
      if (contextLost) return;
      contextLost = true;
      abort.abort();
      warmUp?.cancel();
      stop();
      modelReady = false;
      dragId = null;
      domElem.style.opacity = '0';
      releaseGpu();
      setState('loading');
    };
    const onContextRestored = () => setGlGeneration((n) => n + 1);
    domElem.addEventListener('webglcontextlost', onContextLost);
    domElem.addEventListener('webglcontextrestored', onContextRestored);

    /* ------------------------------ visibility ------------------------------- */
    // Animate only while the section is on screen. The model is fetched while the reader is
    // on the section before this one, so the paced warm-up can finish before they arrive;
    // with Save-Data on, only when the section itself comes on screen (or a link to it is
    // clicked, see below).
    let observer: IntersectionObserver | null = null;
    let stageObserver: IntersectionObserver | null = null;
    let preloadObserver: IntersectionObserver | null = null;
    const saveData =
      (navigator as Navigator & { connection?: { saveData?: boolean } }).connection?.saveData === true;
    if (typeof IntersectionObserver === 'function') {
      observer = new IntersectionObserver(
        (entries) => {
          onScreen = entries[entries.length - 1].isIntersecting;
          if (onScreen) {
            loadModel();
            warmUp?.hurry();
          }
          if (onScreen && modelReady) start();
          else stop();
        },
        { rootMargin: '200px 0px' }
      );
      observer.observe(mount);
      // Arriving here ends a jump started by a link (see below).
      stageObserver = new IntersectionObserver(
        (entries) => {
          atStage = entries[entries.length - 1].intersectionRatio >= 0.5;
          if (atStage) heading = false;
          updateWaiting();
        },
        { threshold: 0.5 }
      );
      stageObserver.observe(mount);
      if (!saveData) {
        const previous = sectionRef.current?.previousElementSibling;
        preloadObserver = new IntersectionObserver(
          (entries) => {
            if (!entries.some((e) => e.isIntersecting)) return;
            preloadObserver?.disconnect();
            loadModel();
          },
          // Without a section before this one, start a screen ahead.
          { rootMargin: previous ? '0px' : '100% 0px' }
        );
        preloadObserver.observe(previous ?? mount);
      }
    } else {
      onScreen = true;
      atStage = true;
      loadModel();
    }

    /* ---------------------------- links to here ----------------------------- */
    // A click on a link to this section starts the download at once (the smooth scroll here
    // takes most of a second), and so does a mouse that rests on one, unless Save-Data is on.
    const linkHere = (target: EventTarget | null) =>
      target instanceof Element ? target.closest(`a[href="#${SECTION_ID}"]`) : null;
    const onLinkClick = (e: MouseEvent) => {
      if (e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
      const link = e.target instanceof Element ? e.target.closest('a[href^="#"]') : null;
      if (!link) return;
      const here = link.getAttribute('href') === `#${SECTION_ID}`;
      // Until the reader arrives; any other in-page link takes them elsewhere.
      heading = here && !atStage;
      if (here) loadModel();
      updateWaiting();
    };
    let hoverTimer = 0;
    // Moving between the parts of one link counts as staying on it.
    const staysOn = (link: Element, e: PointerEvent) =>
      e.relatedTarget instanceof Node && link.contains(e.relatedTarget);
    const onLinkOver = (e: PointerEvent) => {
      if (saveData || loadStarted || e.pointerType !== 'mouse') return;
      const link = linkHere(e.target);
      if (!link || staysOn(link, e)) return;
      window.clearTimeout(hoverTimer);
      hoverTimer = window.setTimeout(loadModel, 100);
    };
    const onLinkOut = (e: PointerEvent) => {
      const link = linkHere(e.target);
      if (link && !staysOn(link, e)) window.clearTimeout(hoverTimer);
    };
    // Wheel, touch or a scrolling key stops a smooth jump short of the stage: the reader has
    // taken over, so the page no longer holds its videos for them. A click (a double click on
    // the link) or a key such as Shift does not stop the jump, so it keeps the hold; the keydown
    // that activates a link comes before its click.
    const scrollKeys = new Set(['ArrowUp', 'ArrowDown', 'PageUp', 'PageDown', 'Home', 'End', ' ']);
    const onUserScroll = (e: Event) => {
      if (!heading || atStage) return;
      if (e instanceof KeyboardEvent && !scrollKeys.has(e.key)) return;
      heading = false;
      updateWaiting();
    };
    const userScrollEvents = ['wheel', 'touchstart', 'keydown'] as const;
    document.addEventListener('click', onLinkClick, true);
    document.addEventListener('pointerover', onLinkOver);
    document.addEventListener('pointerout', onLinkOut);
    for (const type of userScrollEvents) window.addEventListener(type, onUserScroll, { passive: true });

    const handleResize = () => {
      updateCameraOffset();
      // devicePixelRatio changes with browser zoom and when the window moves to another screen.
      const dpr = Math.min(window.devicePixelRatio, 2);
      if (renderer.getPixelRatio() !== dpr) renderer.setPixelRatio(dpr);
      renderer.setSize(mount.clientWidth, mount.clientHeight);
      if (!running && modelReady) renderFrame();
    };
    window.addEventListener('resize', handleResize);
    // A pure devicePixelRatio change (window moved to another screen) fires no resize event.
    let dprQuery: MediaQueryList | null = null;
    const onDprChange = () => {
      handleResize();
      watchDpr();
    };
    const watchDpr = () => {
      dprQuery?.removeEventListener('change', onDprChange);
      dprQuery = window.matchMedia(`(resolution: ${window.devicePixelRatio}dppx)`);
      dprQuery.addEventListener('change', onDprChange);
    };
    watchDpr();

    return () => {
      disposed = true;
      abort.abort();
      warmUp?.cancel();
      stop();
      observer?.disconnect();
      stageObserver?.disconnect();
      preloadObserver?.disconnect();
      document.removeEventListener('click', onLinkClick, true);
      document.removeEventListener('pointerover', onLinkOver);
      document.removeEventListener('pointerout', onLinkOut);
      for (const type of userScrollEvents) window.removeEventListener(type, onUserScroll);
      window.clearTimeout(hoverTimer);
      // This renderer loads nothing any more.
      if (waiting) onWaitingChangeRef.current?.(false);
      timer.dispose();
      domElem.removeEventListener('pointerdown', onPointerDown);
      domElem.removeEventListener('pointermove', onPointerMove);
      domElem.removeEventListener('pointerup', onPointerEnd);
      domElem.removeEventListener('pointercancel', onPointerEnd);
      domElem.removeEventListener('lostpointercapture', onPointerEnd);
      mount.removeEventListener('keydown', onKeyDown);
      domElem.removeEventListener('webglcontextlost', onContextLost);
      domElem.removeEventListener('webglcontextrestored', onContextRestored);
      window.removeEventListener('resize', handleResize);
      dprQuery?.removeEventListener('change', onDprChange);
      retryRef.current = () => {};
      rotateByRef.current = () => {};
      releaseGpu();
      renderer.dispose();
      // A context that is still lost cannot be lost again.
      if (!renderer.getContext().isContextLost()) renderer.forceContextLoss();
      if (domElem.parentNode === mount) mount.removeChild(domElem);
      delete mount.dataset.model;
    };
  }, [glGeneration]);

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

  const ready = modelState === 'ready';
  const loading = modelState === 'idle' || modelState === 'loading';
  const statusText = loading
    ? t.modelLoading
    : modelState === 'error'
      ? t.modelError
      : modelState === 'unsupported'
        ? t.modelUnsupported
        : '';

  return (
    <section ref={sectionRef} className="suguard-3d-fullbleed" id={SECTION_ID}>
      <div className="suguard-3d-sticky">
        {/* A still of the model at stage 0, rendered by this page and placed under the canvas
            where the model will appear (see .suguard-3d-poster in App.css). It stands in until
            the model is drawn, or instead of it, and fades out as the canvas fades in. It is
            fetched with the page (not lazily), so that it is there when a link jumps here. */}
        <div className={`suguard-3d-poster is-${modelState}`} aria-hidden="true">
          <picture>
            <source media={NARROW_QUERY} srcSet="/suguard-3d-poster-narrow.webp" />
            <img src="/suguard-3d-poster-wide.webp" alt="" decoding="async" fetchPriority="low" />
          </picture>
        </div>
        {/* Focusable from code before the model is ready (Retry moves the focus here), and a
            tab stop once it is. */}
        <div
          ref={canvasWrapperRef}
          className="suguard-3d-canvas-full"
          role="img"
          tabIndex={ready ? 0 : -1}
          aria-label={`${t.modelLabel}: ${currentPart.title}`}
        />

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
                aria-current={activeStage === idx ? 'step' : undefined}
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

            {/* The inner span takes the line clamp on short screens (see App.css). */}
            <p className="editorial-description gsap-reveal-item">
              <span className="editorial-description-text">{currentPart.description}</span>
            </p>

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

        {/* The controls are hidden, not removed, until the model is ready: the text above is
            bottom-aligned, so the bar keeps its height. The status line is laid over the bar. */}
        <div className={`suguard-3d-bottombar container${ready ? ' is-ready' : ''}`}>
          <button
            type="button"
            onClick={() => setXrayMode(!xrayMode)}
            aria-pressed={xrayMode}
            className={`suguard-xray-pill ${xrayMode ? 'active' : ''}`}
          >
            <span className="xray-dot" />
            {t.xrayLabel}
          </button>

          {/* The same steps as the arrow keys on the model, without dragging. */}
          <button
            type="button"
            className="suguard-rotate-btn is-left"
            aria-label={t.rotateLeft}
            onClick={() => rotateByRef.current(-0.3)}
          >
            <svg viewBox="0 0 20 20" aria-hidden="true" focusable="false">
              <path d="M15.2 13A6 6 0 1 0 4.8 13" />
              <path d="M1.5 11.8 4.8 13l.6-3.45" />
            </svg>
          </button>
          <div className="suguard-drag-hint" aria-hidden="true">
            {t.dragHint}
          </div>
          <button
            type="button"
            className="suguard-rotate-btn is-right"
            aria-label={t.rotateRight}
            onClick={() => rotateByRef.current(0.3)}
          >
            <svg viewBox="0 0 20 20" aria-hidden="true" focusable="false">
              <path d="M4.8 13A6 6 0 1 1 15.2 13" />
              <path d="M18.5 11.8 15.2 13l-.6-3.45" />
            </svg>
          </button>

          <div className={`suguard-3d-status is-${modelState}`}>
            <p role="status" className="suguard-3d-status-text">
              {loading && <span className="suguard-3d-status-dot" aria-hidden="true" />}
              {statusText}
            </p>
            {modelState === 'error' && (
              <button
                type="button"
                className="suguard-retry-btn"
                onClick={() => {
                  // The retry removes this button: keep the keyboard focus on the model area.
                  canvasWrapperRef.current?.focus({ preventScroll: true });
                  retryRef.current();
                }}
              >
                {t.modelRetry}
              </button>
            )}
          </div>
        </div>
      </div>
    </section>
  );
};
