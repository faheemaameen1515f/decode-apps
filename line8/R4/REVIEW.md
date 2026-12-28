# R4 review

## Found

1. Boot threw in Edge because `measureDrag` sent a plain object to `dispatchEvent`. Status stayed "Page start". Test: `test_event_list_written`.
2. Icons were mounted on the start host and covered the start page. Test: `test_event_list_written`.
3. Multicam was mounted on the program host, so the program monitor showed cameras. Test: `test_event_list_written`.
4. Audio editors were mounted on the mixer host. Test: `test_event_list_written`.
5. Markers, text, template, and shortcuts were stacked on hosts that already held another component. Test: `test_event_list_written`.
6. Project columns shrank until names were one letter. Test: `test_project_columns_do_not_shrink`.
7. The program monitor host had no height, so the overlay drew nothing. Test: `test_event_list_written`.
8. The review page had no picture. Test: `test_event_list_written`.
9. An unknown bus event could have been ignored. Test: `test_bus_list_and_unknown`.
10. Escape during a scrub could have left the preview value. Test: `test_controls_and_scrub`.
11. A missing shell host could have drawn on the document. Test: `test_shell_needs_host`.
12. A component could have called another component instead of the bus. Test: `test_shell_talks_only_on_bus`.
13. A pack could have skipped shared controls. Test: `test_shared_controls_exist`.
14. Hindi caption text could have been lost on the bus. Test: `test_hindi_survives_clone`.
15. Shell destroy could have left bus listeners. Test: `test_destroy_clears_bus`.
16. The same made-up picture could have changed between draws. Test: `test_same_picture_bytes`.
17. Empty project, captions, or markers could have shown a blank hole. Test: `test_empty_states_named`.
18. A menu page could have been missing. Test: `test_menu_pages_listed`.
19. A page picture at one of the three sizes could have been missing. Test: `test_pictures_exist`.
20. Adopt could have added `dc-adopt` again on every set. Test: `test_adopt_marks_native_controls`.

## Repaired

1. `measureDrag` uses `PointerEvent` and always removes the field.
2. Each component has its own host. Icons sit under the start page. Multicam, markers, text, and template sit on More.
3. Project columns keep their width and the list scrolls sideways. The bin column is 110 px in the shell.
4. The program monitor draws the picture under a transparent overlay.
5. The review page gets a video canvas.
6. Multicam cameras get the made-up pictures.
7. Timeline clips use the clip duration for width.
8. `adopt` adds `dc-adopt` once.

## Still open

1. Timeline stand-in, shared-class adopt, overlay tools cut at 1366 x 768, export size line clipped at 1366 x 768, and synthetic drag timing. See NOTES.md.
