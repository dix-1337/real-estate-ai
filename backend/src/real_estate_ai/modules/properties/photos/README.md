# Изображения локального прототипа

Синтетические иллюстрации для вымышленных объявлений. Встроенный инструмент
ImageGen. Каждый снимок иллюстрирует тип жилья и может встречаться
у разных объектов. Локальные WebP экспортированы с помощью Sharp.

## Каталог · 22.12.2026

Встроенный ImageGen, 16 независимых листов 2×2. Источник всех новых иллюстраций —
генерация по тексту без реальных фотографий и адресов. Это примеры жилья,
они не подтверждают планировку, отделку, вид из окна или состояние конкретного
объекта. Для каждого листа порядок слева направо, сверху вниз. Sharp из зависимостей
фронтенда, обрезка по границам с отступом, экспорт в WebP 756×504, quality 84,
effort 5. В Git хранятся готовые файлы. При импорте генератор и Sharp не нужны.

| ID | Назначение |
| --- | --- |
| 10–21 | Бюджетные квартиры, старый ремонт |
| 22–33 | Средний сегмент, обычный современный ремонт |
| 34–43 | Дорогие квартиры, свежая отделка |
| 44–49 | Отдельные комнаты с рабочим местом |
| 50–59 | Одноэтажные и двухэтажные частные дома |
| 60–69 | Фасады домов в 5, 9, 12 и 16 этажей |
| 70–73 | Дополнительные интерьеры частных домов с видом на сад |

[Импорт](../demo.py) подбирает по три иллюстрации для каждого из 200 предложений.
Для квартиры это жилая комната, кухня и фасад, для комнаты — спальня, общая кухня
и фасад, для дома — внешний вид, гостиная и кухня. Для домов также подходят
отдельные интерьеры без городской панорамы. Для квартир чётные ID обозначают
компактный вариант, нечётные — более просторный. Выбор зависит от меблировки,
площади, числа комнат, упоминания большой кухни, этажа и этажности.

Поля ремонта в модели нет. Для иллюстрации берём три уровня отделки по цене за м².
Границы для продажи — 4100 и 5000 BYN, для аренды — 24 и 29 BYN после вычета
фиксированных 200 BYN из месячной цены синтетического объявления. Для нижних
этажей приоритет у интерьеров без панорам с высоты. Характеристики объявления
остаются исходными.

Галереи рассчитываются в неизменном порядке с учётом соседних обложек по новизне,
цене в обе стороны и убыванию площади. Для произвольных фильтров, ручных правок и
подборок возможны повторы. Повторный запуск штатного импорта обновляет только
полностью совпавшие исходные галереи первой версии с исходными UUID, датами,
статусом и полями. Версия обновлённого объекта увеличивается. Ручные изменения
и старые файлы сохраняются.

### Промпты

Для каждого листа соединяются общий текст, вводная для интерьеров (только
листы 10–49) и соответствующий текст ниже.

> Use case: photorealistic-natural. Make a single high-resolution 3:2 landscape photographic contact sheet for a fictional Minsk Belarus housing catalogue. EXACT 2x2 grid of FOUR different full-bleed LANDSCAPE photos, precisely equal quadrants, borders touching at exact center with zero gutters or margins. Unretouched real-estate snapshots taken by ordinary Belarusian homeowners on a phone, natural available daylight, plausible perspective, realistic details and colors, mild imperfections, different viewpoints, no staged styling, no HDR or 3D render. No people, text, watermarks, logos, graphics or labels.

> Typical Minsk flats, modest 2.5m ceilings, PVC tilt-turn windows and white radiators, everyday wear. Different layouts, lighting, colors and camera angles.

**10–13**

> Older inexpensive panel apartments with dated cosmetic repairs, tidy and livable. Top left: small living room with faded apricot wallpaper, folded brown patterned sofa bed, light sheer curtain and chestnut wall unit, from doorway. Top right: view diagonally across a longer living room, olive sofa against beige textured wall, old parquet, red patterned rug, potted plant in sun. Bottom left: compact 6m2 kitchen, blue laminate cabinets, classic white gas stove, small table with oilcloth by window. Bottom right: wider family kitchen with honey-brown veneered cabinets, lightly worn laminate, white fridge, ordinary stools and kettle, light through lace blinds.

**14–17**

> Budget secondary market in old panel blocks. Top left: narrow almost empty single room after tenant moved out, pale blue wallpaper, scuffed faux parquet lino, lace curtain, late sun. Top right: unfurnished wider 18sqm room, off-white painted walls and varnished plank floor, window to leafy yard on right, framed by an old wooden doorway on left. Bottom left: tiny working kitchen, 1990s creamy white laminate cabinets and little green tiles, gas stove, no table. Bottom right: wider empty older kitchen, fitted plain birch cabinet run, white square backsplash tiles, window at left, unoccupied floorspace.

**18–21**

> Budget old homes, worn yet well kept. Top left: side view across tiny bright studio living room with russet foldout sofa and narrow bookcase, window left, wallpaper with subtle vertical stripe. Top right: big family sitting room with patterned blue sofa, wall unit with glass doors, wallpaper and modern flat screen, view towards open hallway on left. Bottom left: tiny 7m kitchen from corner, yellow painted walls, white cabinets, metal sink and old gas hob, open space. Bottom right: larger 1990s kitchen, cherry laminate cupboards and pale square tiles, white upright refrigerator, countertop by window at right.

**22–25**

> Mid-priced ordinary owner-occupied homes renovated around 2016, laminate floor. Top left: smaller warm living room from door, teal sofa, oak TV cabinet, pale sand walls and white net curtains. Top right: wider family living area with a grey L sofa against a soft peach wall, flat woven rug, simple chandelier, sun from left. Bottom left: everyday white compact kitchen with wooden worktop, white appliances, grey tile floor and Roman blind, light from left. Bottom right: larger fitted kitchen, muted olive cabinet doors, cream subway tile, fridge and kettle, warm light, window on right.

**26–29**

> Midpriced freshly repainted unfurnished flats. Top left: compact vacant bright room, pale yellow walls, simple white ceiling fixture, beech laminate and light from right. Top right: spacious vacant living room in greige with a wide opening into the hall and sunlit oak laminate, view from window towards door. Bottom left: compact vacant fitted kitchen, pearl grey cabinets, subtle patterned tile backsplash, cooker, light through blinds. Bottom right: wider kitchen, plain ivory and walnut laminate cabinets, integrated stove and extractor, tile floor, warm sunlight and open space.

**30–33**

> Typical middle class Minsk homes. Top left: cozy compact living room with dusty pink 2-seat sofa, sheer curtain, light oak shelves and laptop table, bright late morning. Top right: large family living room, navy sofa, cream walls, sliding double doors on right and large leafy plant near window, oak effect laminate. Bottom left: little bright clean kitchen with mint cabinets, wood effect counters, steel sink and fridge in panel house. Bottom right: spacious kitchen with pale grey blue cabinets, plain tile floor and big white window, corner angle from hall.

**34–37**

> Modern upper midmarket apartments in Minsk with quality recent renovations, real homes. Top left: compact bright flat with modern ochre sofa, oak parquet and a side window overlooking residential towers, simple pendant. Top right: roomy family living room, a sage green accent wall, low light grey sectional sofa, tall glazing with a Minsk neighbourhood in the distance, late afternoon. Bottom left: compact fitted modern matte white kitchen with warm oak upper cabinets, square window on left. Bottom right: large well-used modern fitted kitchen in dark navy, integrated appliances, terrazzo tiles, large window to right.

**38–41**

> Better modern high rise apartments in Minsk, recently renovated and unfurnished. Top left: small vacant room with warm white walls and tall window with urban view, neat oak floor, black ceiling track. Top right: big empty light grey corner living room, floor-to-ceiling glazing on one wall, herringbone parquet with light shadows, view towards distant modern blocks. Bottom left: small new fitted kitchen, handleless light taupe fronts and tiled backsplash, pale stone counters, white window, realistic limited space. Bottom right: spacious corner kitchen in large family flat, built-in appliances, natural ash cabinetry, sage tiles, side window open, cloudy day.

**42–45**

> Top left: premium compact modern apartment, light grey pull-out sofa, tall window at left, oak storage wall, soft sunlight and linen curtains. Top right: premium large family sitting room with muted green sofa, walnut shelving, clay accents, wide windows overlooking Minsk, afternoon light. Bottom left: inexpensive 12m2 single room for rent with simple single bed, red blanket, birch desk and office chair by the window, pale wallpaper. Bottom right: affordable 14m2 student room with pine bed and blue cover, old desk with chair, shelves and books, darker beige wallpaper.

**46–49**

> Four bedrooms with a writing desk each, for rent in shared flats. Top left: compact 14m2 room with daybed and worn desk by the window, older striped wallpaper, chestnut wardrobe and small rug. Top right: medium 16m2 room with grey fold-out sofa, pale lilac painted walls, simple white desk and black chair, sunlight. Bottom left: larger 20m2 room with simple double bed and mustard coverlet, desk to right, wallpaper, warm wood wardrobe. Bottom right: bright recently updated 21m2 bedroom, sky blue walls and a wide bed with white cotton bedding, light laminate floor, laptop table and chair, light from left.

**50–53**

> Ordinary detached Belarusian suburban houses seen from the garden at standing height, natural lived-in surroundings, apple trees, a fence and modest paths, no luxury landscaping. Four different ONE-STOREY houses only. Top left: modest old pale green painted timber house, white trim, grey corrugated pitched roof, near vegetable garden with marigolds, sunny summer. Top right: older plain sand-lime white brick bungalow with an enclosed porch, faded brown roof, cloudy spring. Bottom left: ordinary 2000s pale yellow rendered single storey house with red metal hipped roof, steps and garden terrace, angled view from the side, September. Bottom right: renovated low red brick house, dark hip roof, terrace with wooden posts, afternoon sun.

**54–57**

> Ordinary detached Belarusian suburban houses seen from the garden at standing height, natural lived-in surroundings, apple trees, a fence and modest paths, no luxury landscaping. Top left: ONE-storey new suburban family home near Minsk, white plaster with timber trim and charcoal metal pitched roof, simple covered garden terrace. Top right: TWO-storey older 1990s boxy cottage of white silicate bricks, brown gable roof, small porch and plain windows, orchard, summer clouds. Bottom left: TWO-storey 1990s red brick house with attic floor, enclosed glazed veranda and grey metal roof, raspberry bushes, sunny. Bottom right: TWO-storey ordinary beige stucco compact cottage with brown metal tile roof and small covered terrace, bright overcast early autumn.

**58–61**

> Top row TWO different detached TWO-storey middle-class houses near Minsk, realistic apple tree gardens with fences. Top left: 2000s light yellow brick home with dark red pitched roof and garden terrace, morning light. Top right: modern family home white facade with grey accents, charcoal gabled roof, rectangular windows, modest wooden terrace, soft light. Bottom row TWO very different FIVE-storey apartment buildings in leafy Minsk courtyards with no storefronts. Bottom left: 1960s grey panel khrushchyovka, patched facade, small mismatched glazed balconies, view through mature birch trees, sunny spring. Bottom right: 1970s five-storey white brick block with red brick bands, entry canopy and old loggias, autumn leaves, grey sky.

**62–65**

> Minsk, Belarus. Exterior views from ordinary apartment courtyards, accurate post-Soviet architecture, glazed loggias, grassy verges, plain asphalt, trees, a few distant parked cars with no identifiable details, no storefronts or signs. Top left: renovated FIVE floor Soviet apartment building with newly insulated pale green and cream facade, near lilacs. Top right: classic NINE storey long grey large panel block with patchwork loggias, slight angle, morning light, trees in foreground. Bottom left: NINE floor red brick 1980s building with white brick patterns, balconies, shot diagonally from small playground on cloudy day. Bottom right: renovated NINE floor insulated beige and orange panel block in western residential district, sun, green slope and footpath.

**66–69**

> Minsk, Belarus. Exterior views from ordinary apartment courtyards, accurate post-Soviet architecture, glazed loggias, grassy verges, plain asphalt, trees, a few distant parked cars with no identifiable details, no storefronts or signs. Four tall different apartment blocks. Top left: TWELVE storey white and grey late Soviet panel tower with rows of weathered balconies, summer sun, low view from birches. Top right: TWELVE floor modern beige and milk chocolate brick block with glassed in balconies and entrance, neighbourhood footpath, late afternoon. Bottom left: SIXTEEN storey mass housing high rise in Minsk, white panels with regular blue bands and glazed loggias, hazy clouds, far enough away to see roof. Bottom right: SIXTEEN storey recent new build, graphite and cream exterior with terracotta panels, tall grey framed windows, blue sky and maples in foreground.

**70–73**

> Four interiors of detached family homes on outskirts of Minsk Belarus. Ground floor windows overlooking a private garden with apple trees, no towers. Top left: well-kept older cottage sitting room with patterned wallpaper, warm wood floor, a comfortable brown sofa and a plain wooden cabinet, everyday objects, side window. Top right: large completely UNFURNISHED renovated living room with wooden floor, white walls, a glazed door to the garden and a second window, shadows of leaves. Bottom left: spacious ordinary family kitchen in 1990s brick cottage with honey colored timber cupboards, gas cooker, a dining table, warm afternoon. Bottom right: newer family kitchen in detached suburban house, light grey cabinets, wood worktop, plain cream tile floor, wide horizontal window to private garden, no dining furniture.

## Архив каталога · 21.12.2026

`1.webp`–`9.webp` получены из одного листа по строкам слева направо.
После импорта доступны через API объектов и закрытое хранилище S3.

> Create one photorealistic 3 by 3 real estate contact sheet, landscape 3:2, high resolution. Exactly NINE equal rectangular landscape photos, rows at exact thirds, columns at exact thirds, touching edge to edge, absolutely no gutters, borders, logos, labels or people. Each tile fills its frame. These are sample housing photographs for a Minsk listings site. Natural window light, straight verticals, realistic, warm interiors in Belarus, distinct compositions and hues. Top row: bright modern living room in oak and pale green with long windows and a sofa; inviting midrise apartment building with red brick terraces in a leafy courtyard; warm Nordic dining kitchen with wood fronts. Middle row: low modern detached gabled house with a front lawn; a different traditional red brick house in a green garden; bright family living and dining room in a cottage with french windows. Bottom row: modest single bedroom to rent with a desk and a window; spacious tasteful blue double bedroom looking over town; small sunny apartment living room with terracotta armchair, white walls and tall bookshelves. Produce the entire 3x3 photographic atlas, without spacing or outer margin.

## Главная страница

`frontend/src/_pages/home/minsk.webp` — самостоятельная иллюстрация для обложки.

> A single wide panoramic architectural photograph for the hero of a sophisticated Minsk real estate catalogue. Warm early autumn afternoon light on a contemporary European residential block in a quiet Belarusian neighbourhood, warm ivory stone and reddish brick with elegant dark-framed glass balconies, mid-rise buildings partly hidden in mature trees, rooftop terraces with plants, pale clear blue sky, very realistic fine details, natural crisp shadows. The main beautiful facade fills the right two thirds with a strong corner perspective. On the left, a dark leafy canopy at the top and shaded trees receding into a landscaped pedestrian garden court provide calm negative space. Eye level with a slight upward tilt. Calm beautiful lifestyle, believable apartment architecture. Ultra wide landscape 2.4:1. One full bleed photo only, no people, no text, no cars, no logos, no illustration, no UI.
