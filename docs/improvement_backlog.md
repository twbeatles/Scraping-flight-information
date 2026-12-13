# Flight Bot 개선 백로그

- 작성일: 2026-12-13
- 기준 커밋: `756d8f1` (main)
- 방법: fast-anything `fast_scan` 프로파일링 + 코드 확인 + 기존 감사 문서(`PROJECT_AUDIT.md`, `SCRAPING_AUDIT.md`) 잔여 항목 대조
- 범위: 이 문서는 **열린 항목만** 기록한다. 완료 이력은 `PROJECT_AUDIT.md` §10 Remediation Status를 따른다.

## 0. 완료 라운드 (2026-12-13)

D-1, B-1, B-2, C-1, C-2, C-3, C-4, C-5, 국제선 status 폴링 진행 피드백, P-2를 모두 반영했다.
적용 내역과 최종 검증(`pytest` 236 passed · `pyright` 0 · `ruff` 통과 · LF 305 OK · 벤치마크 exit 0)은
`PROJECT_AUDIT.md` §10 "개선 백로그 라운드" 항목을 본다. 아래는 그 이후에도 남아 있는 항목이다.

## 1. 현재 게이트 상태 (2026-12-13 실측)

| 게이트 | 결과 |
| --- | --- |
| `python -m pytest -q` | 236 passed, 2 skipped |
| `pyright --warnings` | 0 errors, 0 warnings |
| `python scripts\check_tracked_text.py --check-lf` | 305 files OK |
| `ruff check .` | All checks passed |
| `python scripts\perf_benchmark.py` | 정상 종료 (launch delay 제외 병렬 speedup 별도 표기) |
| live probe / smoke | 이번 점검에서 미실행 (네트워크 실사이트 호출) |

## 2. 개선 항목

우선순위: **High** = 사용자에게 보이는 데이터 손실·오동작 / **Medium** = 정확도·일관성·유지보수 위험 / **Low** = 성능·편의.

### Low (성능)

현재 수치는 실사용 규모(수백~1,000행)에서 체감 문제가 없다. 결과가 수천 건 이상으로 늘거나 필터 조작이 끊기는 제보가 있을 때 진행한다.

#### P-3. `ResultTable.update_data`의 행 단위 아이템 생성 — 보류

- **위치:** [ui/components_result_table/table.py](../ui/components_result_table/table.py#L119-L201)
- **현상:** 3,000행에 약 0.2s. 행마다 13개 `QTableWidgetItem`과 툴팁 문자열을 만들고, 최저가 행은 열을 다시 순회한다.
- **제안:** 단기적으로는 현 구조 유지가 맞다. 대량 결과가 일상화되면 `QAbstractTableModel` + `QSortFilterProxyModel`로 전환해 필터를 proxy에서 처리하고 툴팁을 `data(ToolTipRole)`에서 지연 생성한다. 단, `formatting.SortableItem`/`SORT_ROLE` 정렬 계약과 `get_flight_at_row`의 원본 인덱스 매핑을 함께 옮겨야 하는 큰 변경이다.

## 3. 기존 감사에서 이어지는 운영 항목

| 항목 | 상태 | 비고 |
| --- | --- | --- |
| 실사이트 드리프트 자동 감지 | 열림 (의도적 수동) | CI 미실행. 릴리스 전 `live_selector_probe` / `live_smoke_search` 수동 실행 체크리스트가 `claude.md`에 고정됨. 네트워크 가능한 self-hosted runner에서 주 1회 스케줄 실행을 검토할 만하다. |
| `ParallelSearcher` facade | 유지 결정됨 | 조치 불필요. |

각 항목은 `claude.md` Editing Checklist(테스트 추가, hiddenimports 확인, pytest·pyright·LF·`git diff --check`)를 따른다. 새 모듈 추가가 없는 항목은 PyInstaller spec 변경이 필요 없다.
