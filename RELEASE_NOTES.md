# RE1 HD Annotated Map - Survivor's Notes 1.1.0

## English

- **Korean is now a separate language pack.** Korean players: also download `RE1-HD-Annotated-Map-Korean-1.1.0.zip` and copy `scripts/RE1HD.AnnotatedMap.ko.lang` into `scripts/`. An existing `Language=ko` keeps working once the pack is there; without it the map shows English. The mod file is smaller without the built-in Korean.
- Language packs: a map language can now be added as a separate file. Copy the pack (for example `RE1HD.AnnotatedMap.th.lang`) into `scripts/` and set `Language=th` in `scripts/RE1HD.AnnotatedMap.ini`. The `\` key then switches between English and the pack. Texts a pack does not cover stay in English, so packs keep working with later versions. Translators: see the [language pack guide](https://github.com/eggu/resident-evil-hd-annotated-map/blob/main/docs/LANGUAGE_PACKS.md).
- Also includes 1.0.4 and 1.0.5: fewer repeated memory checks on Windows (fewer frame drops), fuel tanks under Common Items (7) with names shown when H shows all item names, and enemy markers that recognise visited combined map sections (east-wing Winding Corridor and Bathroom).
- Update: close the game and copy `scripts/RE1HD.AnnotatedMap.asi` over the old one. Keep your `scripts/RE1HD.AnnotatedMap.ini`.

## 한국어

- **한국어가 별도 언어팩으로 분리되었습니다.** 한국어를 쓰려면 `RE1-HD-Annotated-Map-Korean-1.1.0.zip`도 받아 `scripts/RE1HD.AnnotatedMap.ko.lang`을 `scripts/`에 복사하세요. 기존 `Language=ko` 설정은 언어팩만 넣으면 그대로 동작하며, 언어팩이 없으면 지도는 영어로 표시됩니다. 내장 한국어가 빠져 모드 파일이 작아졌습니다.
- 언어팩: 지도 언어를 별도 파일로 추가할 수 있습니다. 언어팩 파일(예: `RE1HD.AnnotatedMap.th.lang`)을 `scripts/`에 복사하고 `scripts/RE1HD.AnnotatedMap.ini`에서 `Language=th`로 바꾸세요. `\` 키는 영어와 언어팩을 전환합니다. 언어팩에 없는 문구는 영어로 나오므로 이후 버전에서도 언어팩을 그대로 쓸 수 있습니다. 번역자용 안내: [언어팩 안내](https://github.com/eggu/resident-evil-hd-annotated-map/blob/main/docs/LANGUAGE_PACKS.md)(영어).
- 1.0.4와 1.0.5 변경도 포함합니다: Windows에서 반복 메모리 조회 감소(프레임 저하 감소), 연료통을 일반 아이템(7)으로 분류하고 H로 모든 아이템 이름을 켜면 이름 표시, 합쳐진 지도 구역(동관 굽은 복도·욕실) 방문을 적 표시에 반영.
- 업데이트: 게임을 종료하고 `scripts/RE1HD.AnnotatedMap.asi`를 기존 파일 위에 덮어씁니다. 기존 `scripts/RE1HD.AnnotatedMap.ini`는 그대로 두세요.
