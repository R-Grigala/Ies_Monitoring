# სეისმური სადგურები — ადმინის frontend, დავალებები

## მიზანი

შიდა გვერდი `/<lang>/seismic_stations`, სადაც უფლების მქონე მომხმარებელი სადგურებს ნახავს, დაამატებს, შეცვლის და წაშლის. API უკვე მზადაა (`/api/seismic_stations`), ამიტომ backend-ში ცვლილება არ სჭირდება. ნიმუშად აიღე `seismic_events` გვერდი: `events.html`, `events.js`, `createEvent.*`, `editEvent.*`, `deleteEvent.js`.

API-ს აღწერა: [`09-api-inventory.md`](../../docs/ka/09-api-inventory.md), სექცია „Seismic Stations“.

---

## 1. გვერდის route

- **სად:** `app/views/seismic_stations/routes.py`, იმავე `seismic_stations_blueprint`-ში.
- **რა:** `/seismic_stations` და `/<lang>/seismic_stations`. ენის გადამისამართება გააკეთე ისე, როგორც `published_stations`-ში.
- **template:** `stations.html`.
- **უფლებები:** გვერდი სერვერზე ღიაა, ისევე როგორც events. მონაცემებს API იცავს, ღილაკებს კი JS მალავს უფლებების მიხედვით.

## 2. ნავბარის ბმული

- **სად:** `app/static/js/navbar.js`.
- **როდის ჩანს:** თუ `user?.can_station_view || user?.can_station_edit`. ეს ველები `/api/accounts/ourself`-ს უკვე აქვს.
- **ბმული:** `i18n.localizePath("/seismic_stations")`, ტექსტი `nav.stations` („Stations“ / „სადგურები“).

## 3. სიის გვერდი

**template:** `app/templates/seismic_stations/stations.html`. გააფართოვე `base.html` და ბოლოში include-ით ჩასვი create და edit მოდალები.

**ცხრილის სვეტები:** სტატუსი, კოდი, ქსელის კოდი, ადგილმდებარეობა, განედი, გრძედი, სიმაღლე(მ), გახსნის დღე, დახურვის დღე, ტიპი, გამოჩენა, ბოლო რედაქტორი, ბოლო რედაქტირება (UTC), მოქმედება.

| სვეტი | API ველი | ჩვენება |
|---|---|---|
| სტატუსი | `status` | badge: `active` მწვანე, `inactive` ნაცრისფერი, `maintenance` ყვითელი |
| გამოჩენა | `is_visible` | ხატულა ან badge (კი / არა) |
| ბოლო რედაქტორი | `last_editor.name` | თუ `kind === "service"`, დაურთე პატარა „service“ ნიშანი |
| ბოლო რედაქტირება | `last_edited_at` | `YYYY-MM-DD HH:MM:SS` |
| ცარიელი ველი | `null` | `-` |

**JS:** `app/static/js/seismic_stations/stations.js`.

1. ჯერ `GET /api/accounts/ourself`, საიდანაც მიიღებ `canView` და `canEdit` მნიშვნელობებს.
2. თუ არც ერთი უფლება არ აქვს, აჩვენე შეტყობინება „არ გაქვთ წვდომა“ და შეჩერდი.
3. თუ `canEdit` false-ია, დამალე „დამატების“ ღილაკი და მოქმედების სვეტი.
4. სია ჩატვირთე `window.makeApiRequest("/api/seismic_stations/?" + query)`-ით.
5. ყველა ტექსტი გაატარე `escapeHtml`-ში, როგორც `events.js`-შია.
6. ჩატვირთვის, ცარიელი სიისა და შეცდომის მდგომარეობები აჩვენე placeholder-ით.

## 4. ფილტრები და გვერდები

**ფილტრის პანელი ცხრილის ზემოთ.** query პარამეტრები:

| პარამეტრი | კონტროლი |
|---|---|
| `q` | ძებნის ველი (კოდი ან ადგილმდებარეობა), 300ms debounce |
| `network_code` | ტექსტური ველი |
| `status` | select: ყველა / active / inactive / maintenance |
| `station_type` | ტექსტური ველი |
| `is_visible` | select: ყველა / კი / არა |

**გვერდები:** `limit` (მაგ. 50) და `offset`. პასუხში მოდის `total`, რომლითაც დათვალე გვერდების რაოდენობა. pagination-ის მარკაპი აიღე `events.html`-დან (`eventsPagination`).

**დალაგება:** API ყოველთვის `network_code`, `station_code` თანმიმდევრობით ალაგებს. სვეტით დალაგება backend-ს ჯერ არ აქვს. თუ დაგჭირდება, ცალკე backend დავალებად დაწერე.

## 5. სადგურის დამატება (მოდალი)

**ფაილები:** `app/templates/seismic_stations/createStation.html` (include) და `app/static/js/seismic_stations/createStation.js`.

**ფორმის ველები:**

| ველი | ტიპი | წესი |
|---|---|---|
| `station_code`* | text | maxlength 8, space-ის გარეშე; კლიენტზე `toUpperCase()` |
| `network_code`* | text | maxlength 8, space-ის გარეშე; კლიენტზე `toUpperCase()` |
| `latitude`* | number | step any, -90…90 |
| `longitude`* | number | -180…180 |
| `elevation` | number | მეტრები |
| `location` | text | maxlength 255 |
| `open_date`, `close_date` | date | `YYYY-MM-DD` |
| `station_type` | text | maxlength 50; შეგიძლია `<datalist>` სიიდან უკვე არსებული ტიპებით |
| `status` | select | default `active` |
| `is_visible` | checkbox | default ჩართული |

**გაგზავნა:** `POST /api/seismic_stations/` JSON-ით. ცარიელი ველები ან არ გაგზავნო, ან გაგზავნე `null`-ად.

**კლიენტის ვალიდაცია:** `close_date >= open_date` და სავალდებულო ველები. ეს მხოლოდ მომხმარებლის მოხერხებულობისთვისაა, საბოლოო შემოწმებას API აკეთებს.

**შეცდომები:** `error.status` შეამოწმე `makeApiRequest`-ის catch-ში.

| პასუხი | რა აჩვენო |
|---|---|
| `400` | `error.message` მოდალის alert-ში |
| `409` | „ამ ქსელში ასეთი კოდით სადგური უკვე არსებობს“ |
| `403` | „არ გაქვთ უფლება“ |

**წარმატებისას:** დახურე მოდალი, `showAlert("alertPlaceholder", "success", ...)`, ჩატვირთე სია თავიდან.

## 6. სადგურის რედაქტირება (მოდალი)

**ფაილები:** `app/templates/seismic_stations/editStation.html` და `app/static/js/seismic_stations/editStation.js`.

1. მოდალის გახსნისას ჩატვირთე `GET /api/seismic_stations/<id>`, რომ მონაცემები ახალი იყოს, და შეავსე ფორმა.
2. გაგზავნე `PATCH /api/seismic_stations/<id>` მხოლოდ შეცვლილი ველებით. საწყისი მნიშვნელობები შეინახე და შეადარე.
3. ველის გასუფთავება ნიშნავს `null`-ის გაგზავნას. ეს ეხება `location`, `elevation`, `open_date`, `close_date` და `station_type` ველებს.
4. სავალდებულო ველები (კოდები, კოორდინატები) ცარიელი არ უნდა დარჩეს. PATCH-ზე მათი `null` API-ს `400`-ს აძლევს.
5. შეცდომები დაამუშავე ისევე, როგორც დამატებისას. შეცვლილ კოდზე შეიძლება მოვიდეს `409`.
6. თუ არაფერი შეცვლილა, მოთხოვნა არ გააგზავნო, უბრალოდ დახურე მოდალი.

## 7. წაშლა

**ფაილი:** `app/static/js/seismic_stations/deleteStation.js`. ნიმუშად აიღე `deleteEvent.js`.

1. `window.confirmDelete({...})` ტექსტით „წაიშალოს სადგური GO.TBLG?“.
2. `DELETE /api/seismic_stations/<id>`, შემდეგ success alert და სიის თავიდან ჩატვირთვა.

## 8. თარგმანები

- **სად:** `app/static/js/i18n.js`, ორივე ენაში (`en` და `ka`).
- **გასაღებები:** `stations.*` (სათაური, სვეტები, ფილტრები, ფორმის ლეიბლები, ღილაკები, შეტყობინებები, სტატუსების სახელები, „კი/არა“) და `nav.stations`.
- **არ აურიო:** `stations_public.*` საჯარო გვერდს ეკუთვნის და იქ არ შეცვალო.

## 9. სტილი

- **სად:** `app/static/css/styles.css`, კლასები `stations-admin-*` პრეფიქსით. ასე `published-*` და `stations-col-*` კლასებს არ შეეჯახება.
- **დიდი ეკრანი:** ცხრილი ფართოა (14 სვეტი), ამიტომ ჩასვი `table-responsive`-ში, ხოლო კოდის სვეტი გააკეთე sticky.
- **ტელეფონი:** შეგიძლია დამალო სიმაღლე, ტიპი და რედაქტორის სვეტები.

## 10. (არასავალდებულო) რუკა

სადგურები Google Maps-ზე (`GOOGLE_MAPS_API_KEY` უკვე არსებობს).

- **ნიმუში:** `seismic_events/map.js`.
- **მარკერი:** ფერი სტატუსის მიხედვით, popup-ში კოდი და ადგილმდებარეობა.
- **სინქრონი:** რუკა ცხრილივით ფილტრულ სიას უნდა აჩვენებდეს.

## 11. ტესტები და შემოწმება

1. დაამატე pytest `tests/test_seismic_stations_api.py`-ში: `/ka/seismic_stations` აბრუნებს 200-ს, `/seismic_stations` კი 302-ს. ნიმუშია `test_published_stations_page`.
2. ხელით შეამოწმე სამი მომხმარებლით:
   - **`can_station_edit`:** ყველაფერი მუშაობს.
   - **მხოლოდ `can_station_view`:** სია ჩანს, დამატების, რედაქტირებისა და წაშლის ღილაკები არა.
   - **უფლების გარეშე:** ნავბარში ბმული არ ჩანს, გვერდზე „არ გაქვთ წვდომა“.
3. შეამოწმე `409` (დუბლიკატი კოდი), `close_date < open_date` და ველის გასუფთავება (`null`).
4. ორივე ენა და ტელეფონის ზომის ეკრანი.

## 12. დოკუმენტაცია

- `docs/en/09-api-inventory.md` და `docs/ka/09-api-inventory.md`: Web UI ცხრილში დაამატე ხაზი `/<lang>/seismic_stations | Seismic stations admin | can_station_view / can_station_edit`.
- README-ში მიუწერე „+ Web UI“.

---

**სავარაუდო თანმიმდევრობა:** 1 → 2 → 3 → 8 → 7 → 5 → 6 → 4 → 9 → 11 → 12, ბოლოს 10.

**მზადაა, როცა:** სადგურის სრული ციკლი (დამატება, ნახვა, ფილტრი, რედაქტირება, წაშლა) ორივე ენაზე მუშაობს და view-only მომხმარებელი ვერაფერს ცვლის.
