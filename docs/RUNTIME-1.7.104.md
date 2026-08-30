# Skyrim 1.7.104 port record

This record separates what is reproducible from public source from what was
observed only in a published Nexus binary. It is deliberately not a claim that
this fork reproduces unpublished upstream source.

## Provenance

- Public upstream: <https://github.com/maartenharms/apparel-preview>
- Public upstream source baseline: `4dea0cfb07160a6acfbbe945503d63eabbfc5ef8`
  (`v0.4.3` era)
- Public source license: GPL-3.0
- Ensrick runtime branch: `ensrick/runtime-1.7.104`
- CommonLibSSE-NG: `v6.7.1`, commit
  `70c1acd5261210982bd52f6d4468a082fe04d798`
- Nexus release inspected: Apparel Preview `1.1.2`, file `796710`, uploaded
  2026-08-28
- Nexus archive SHA-256:
  `86F63DE2AC94527B489ED19E30F9A460EAD92BBC40321672C479CD4F47FCCDBC`
- Nexus DLL SHA-256:
  `ACBAB56A054894C612D45ED3A095F7C05D0981A97CD48805DB49D97136B4A3E9`

At audit time the public repository had no `1.1.2` tag, branch, or source
commit. String and symbol inspection of the Nexus DLL indicates unpublished
work for Fitting Room suspension/resumption and a MenuStudio soft API. Those
contracts are not guessed here. This fork adds a source-controlled hover mode
and menu-selection fallback, but does not describe itself as binary-equivalent
to upstream `1.1.2`.

## Exact runtime evidence

The target executable was inspected offline; Skyrim was not launched.

- `SkyrimSE.exe` version: `1.7.104.0`
- Executable SHA-256:
  `846EFCCF0C1374D71F892907F46549560F2FCB0A75CB87A3EED438BAA0F1402F`
- Address Library database: `versionlib-1-7-104-0.bin`
- Database format: 5
- Database entries: 565,759
- Database SHA-256:
  `8AAB3DD251D135B849BD983F86A4A205C920FA3E81F8E30C0E63CCFEF9423842`

`tools/verify_runtime.py` resolves the relocation IDs, maps them into the PE
image, and verifies the direct calls and (where needed) the visitor-vtable
anchor. The exact verified call offsets are:

| Purpose | Caller ID | Callee ID | Anchor ID | Offset |
|---|---:|---:|---:|---:|
| Worn pass | 24725 | 16096 | 195851 | `+0x1EF` |
| Worn mask | 24724 | 16044 | - | `+0x80` |
| Apply addon | 24736 | 17792 | - | `+0x302` |
| Hover tracker | 51897 | 16004 | - | `+0x22C` |

The build keeps its static hints limited to runtimes for which an executable
was actually measured. It does not treat a version range as proof that a stale
in-function offset is safe.

## Build result

- Ensrick DLL SHA-256:
  `43489F7BC9BE9A9614857BFAA663EBD829AF93AA528DD9ACDA8546B66E9CAE9D`
- Architecture: x64
- Exported entry points: `SKSEPlugin_Load`, `SKSEPlugin_Query`,
  `SKSEPlugin_Version`
- Plugin metadata: `1.1.2`, structurally independent, Address Library runtime
  compatibility
- Unit tests: `PreviewSetTests: all passed`
- Local-path scan: clean after `/experimental:deterministic` and `/pathmap`
- Determinism check: two successive release links produced the same SHA-256

The DLL was built twice from the same source and object graph to confirm the
link output is deterministic. It was not loaded into Skyrim as part of this
audit.

## Dependency boundary

This repository does not redistribute or install the runtime dependencies.

| Component | Role | Required to enable this build? |
|---|---|---|
| SKSE64 | Native plugin loader | Yes |
| Address Library | Runtime relocation database | Yes |
| Show Player In Inventory or Show Player In Menus | Makes the player visible in supported menus | Yes for the feature to be useful |
| FLICK | In-game settings UI | No; INI settings remain available |
| Dynamic Inventory Icon Injector | Eye/preview icon integration | No |

Show Player In Inventory's current author instructions prohibit AI-authored
modification or ports. This project therefore does not patch or port it. Any
camera companion, FLICK, or Dynamic Inventory Icon Injector deployment is a
separate mod-selection and compatibility decision.

## Reproduction

1. Clone recursively so the pinned CommonLibSSE-NG commit is present.
2. Set `APPAREL_VCPKG_ROOT` if vcpkg is not under
   `%USERPROFILE%\\source\\repos\\vcpkg`.
3. Run `tools\\build.bat` from a non-interactive shell.
4. Inspect `tools\\build.log` and the staged files under
   `build\\release\\stage`; the build never writes into a game or mod-manager
   directory.
5. Run `tools\\verify_runtime.py` with the exact executable and Address Library
   database before promotion.

No runtime compatibility claim is based on launching a user's game, and no
game launch is part of this build procedure.
