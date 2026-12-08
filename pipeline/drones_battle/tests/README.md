# Testy areny (`tests/`)

```bash
pip install -r requirements-dev.txt          # pytest (raz)
python -m pytest pipeline/drones_battle/tests # z katalogu głównego repozytorium
```

Testy nie wymagają SITL ani okien (DroneKit i MAVProxy są zastępowane atrapami; `test_sitl_probe.py` wysyła prawdziwe ramki MAVLink przez lokalny UDP). Stan na 2026-12-08: 86 testów, ok. 15 s (testy GUI są pomijane, gdy Tk nie może otworzyć okna).

| Plik | Co sprawdza | Testy i funkcje pomocnicze |
|---|---|---|
| `__init__.py` | znacznik pakietu | – |
| `test_geo.py` | `pipeline/math/geodesy.py` | `test_round_trip_is_identity`, `test_distance_matches_haversine_within_a_centimetre`, `test_specification_coordinates`, `test_altitude_is_down_positive`, `test_enu_is_right_handed_mapping` |
| `test_referee.py` | sędzia: kolizje ciągłe, kamikaze, anty-camping, kolejność rozstrzygania | `test_head_on_pass_between_samples_is_detected`, `test_parallel_flight_keeps_distance`, `test_static_drones`, `test_hit_kills_attacker_only_without_kamikaze`, `test_kamikaze_defender_dies_with_its_victim`, `test_kamikaze_takes_down_only_one_attacker`, `test_defender_inside_exclusion_sphere_cannot_shoot`, `test_simultaneous_hit_and_arrival_goes_to_defenders`, `test_fast_attacker_cannot_tunnel_through_target`, `test_all_down_and_timeout`, `test_stale_drone_is_ignored`, `test_closest_approach_is_recorded_for_near_misses`; pomocnicze `_states`, `_far_layout` |
| `test_safety.py` | Safety Limiter | `test_invalid_commands_hover`, `test_speed_limit_keeps_direction`, `test_vertical_limit`, `test_valid_command_passes_unchanged`, `test_floor_forces_climb`, `test_wall_slows_down_and_pushes_back`, `test_defender_pushed_out_of_exclusion_sphere`, `test_team_speed_limits`; fixture `limiter` |
| `test_sandbox.py` | piaskownica strategii | `test_inline_exception_means_hover`, `test_inline_filters_foreign_drones`, `test_game_info_is_passed_when_requested`, `test_dotted_module_reference`, `test_missing_function_is_reported`, `test_process_survives_infinite_loop_and_restarts`, `test_process_exception_is_contained`; pomocnicze `_call`, `_ask` |
| `test_match_kinematic.py` | pełne mecze i turniej na modelu kinematycznym | `test_default_toml_matches_dataclass_defaults`, `test_full_match_is_fast_and_deterministic`, `test_crashing_attackers_lose_on_time`, `test_hanging_strategy_does_not_freeze_the_arena`, `test_kinematic_velocity_response`, `test_tournament_runs_all_pairings`, `test_parse_overrides`, `test_strategy_views_hide_nothing_but_copy_everything`, `test_layout_matches_specification`, `test_every_example_team_plays_without_errors`, `test_5v5_layout_and_ports`, `test_every_hit_is_reported_to_the_map_backend` |
| `test_match_analysis.py` | analiza nagrań i `replay --analyze` | `test_near_miss_is_split_into_horizontal_and_vertical`, `test_report_marks_stale_drones_hits_and_sparse_telemetry`, `test_replay_analyze_uses_the_newest_recording`; pomocnicza `_frames` |
| `test_submissions.py` | katalogi i ZIP-y studentów, walidacja, przerwanie meczu, proces okna 3D | `test_template_is_valid_and_hidden`, `test_missing_file_and_syntax_error`, `test_runtime_error_bad_output_and_foreign_ids`, `test_hanging_import_times_out`, `test_helper_modules_with_the_same_name_do_not_mix`, `test_zip_layouts_and_path_traversal`, `test_tournament_with_student_folders`, `test_example_teams_are_listed`, `test_cancel_stops_a_running_match`, `test_visualizer_process_reused_between_matches`; pomocnicze `_team`, `_entry` |
| `test_sitl_backend.py` | telemetria SITL (z atrapami DroneKit) | `test_positions_are_brought_to_the_same_instant`, `test_duplicate_messages_are_ignored_and_counted`, `test_telemetry_delay_is_measured_against_the_autopilot_clock`; `test_wind_is_written_only_when_it_changes`; fixture `sitl`, pomocnicza `_message`, atrapa `_FakeVehicle` |
| `test_sitl_probe.py` | sprawdzanie dronów SITL przed meczem | `test_probe_reports_online_offline_and_sysid`, `test_probe_reports_connection_errors`; pomocnicze `_config`, `_send_heartbeats` |
| `test_arena_gui.py` | GUI (pomijane bez ekranu) | `test_theme_uses_the_team_colours_of_the_3d_view`, `test_settings_reach_the_config`, `test_examples_listed_and_checkbox_toggles`, `test_probe_result_is_shown_and_gates_the_match`; fixture `app` |
| `test_mavproxy_arena.py` | moduł mapy MAVProxy | `test_module_opens_the_map_with_a_longer_limit`, `test_map_failure_keeps_the_module_alive`, `test_team_colours_and_view_fit`, `test_without_map_or_teams`, `test_kills_hide_drones_and_show_one_explosion_per_collision`, `test_separate_hits_get_separate_explosions`, `test_explosion_icon_is_transparent_around_a_bright_core`, `test_map_events_datagrams`; atrapy `FakeSlipMap`, `FakeSettings`, pomocnicze `arena_module`, `_free_udp_port`, `_mpstate`, `_position`, `_deliver` |
| `test_window_layout.py` | ustawienie okna 3D na prawej połowie ekranu | `test_right_half_of_work_area`, `test_wmctrl_unmaximizes_then_moves`, `test_wmctrl_skipped_without_wmctrl_or_off_linux` |

Strategie-„psujki” używane w testach: [`strategies/`](strategies/README.md).
