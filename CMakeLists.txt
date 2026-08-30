cmake_minimum_required(VERSION 3.21)

# "Apparel Preview" - preview armor on the player in Container/Barter menus
# without equipping. This fork keeps the upstream multi-runtime design and
# adds a statically verified Skyrim 1.7.104 path.
project(ApparelPreview VERSION 1.1.2 LANGUAGES CXX)

if(MSVC)
    # Do not publish a developer's local checkout path through __FILE__ or
    # std::source_location, and make the PE link deterministic.
    add_compile_options("/experimental:deterministic" "/pathmap:${CMAKE_SOURCE_DIR}=.")
    add_link_options("/Brepro")
endif()

# Upstream's registry pin resolves CommonLibSSE 3.6.0 (2022). That build only
# understands Address Library formats 1/2; Skyrim 1.7.99+ uses format 5. Keep
# the exact compatible CommonLib source revision visible and auditable instead
# of depending on a mutable registry entry.
set(BUILD_TESTS OFF CACHE BOOL "Do not build CommonLib's tests" FORCE)
set(SKSE_SUPPORT_XBYAK ON CACHE BOOL "Enable CommonLib trampoline support" FORCE)
add_subdirectory(extern/CommonLibSSE-NG)
include(extern/CommonLibSSE-NG/cmake/CommonLibSSE.cmake)
# jsoncpp's exported config predates CMake 3.5's policy floor.
set(CMAKE_POLICY_VERSION_MINIMUM 3.5)
find_package(jsoncpp CONFIG REQUIRED)  # DIII_API.h passes Json::Value across the API
unset(CMAKE_POLICY_VERSION_MINIMUM)
find_package(imgui CONFIG REQUIRED)  # FLICK/FUCK API surface (FUCK_API.h needs imgui >= 1.92 types)

add_commonlibsse_plugin(${PROJECT_NAME}
    SOURCES
        src/PCH.h
        src/plugin.cpp
        src/VersionCheck.h
        src/VersionCheck.cpp
        src/PreviewSet.h
        src/Settings.h
        src/Settings.cpp
        src/REAugments.h
        src/REAugments.cpp
        src/PreviewSession.h
        src/PreviewSession.cpp
        src/MenuWatcher.h
        src/MenuWatcher.cpp
        src/ListMarker.h
        src/ListMarker.cpp
        src/HoverTracker.h
        src/HoverTracker.cpp
        src/BipedHooks.h
        src/BipedHooks.cpp
        src/InputListener.h
        src/InputListener.cpp
        src/NavButton.h
        src/NavButton.cpp
        src/DIIIIntegration.h
        src/DIIIIntegration.cpp
        src/SettingsUI.h
        src/SettingsUI.cpp
)

target_compile_features(${PROJECT_NAME} PRIVATE cxx_std_23)
target_precompile_headers(${PROJECT_NAME} PRIVATE src/PCH.h)
target_include_directories(${PROJECT_NAME} PRIVATE extern)
target_link_libraries(${PROJECT_NAME} PRIVATE JsonCpp::JsonCpp imgui::imgui)
# FLICK / FUCK is consumed at runtime via its C-ABI (extern/FUCK_API.h +
# FUCK.dll's RequestFUCK export); we only need imgui's headers/types for the
# API surface, FUCK.dll does the rendering.
target_compile_definitions(${PROJECT_NAME} PRIVATE IMGUI_DEFINE_MATH_OPERATORS)

# Pure-logic unit tests (no RE/engine deps).
add_executable(PreviewSetTests tests/test_preview_set.cpp)
target_compile_features(PreviewSetTests PRIVATE cxx_std_23)
target_include_directories(PreviewSetTests PRIVATE src)

if(NOT DEFINED OUTPUT_FOLDER)
    # Never deploy into a game or third-party mod-manager instance as a build
    # side effect. Promotion into MO2 is a separate, reversible operation.
    set(OUTPUT_FOLDER "${CMAKE_BINARY_DIR}/stage")
endif()
set(DLL_FOLDER "${OUTPUT_FOLDER}/SKSE/Plugins")
message(STATUS "ApparelPreview deploy folder: ${DLL_FOLDER}")
add_custom_command(TARGET ${PROJECT_NAME} POST_BUILD
    COMMAND "${CMAKE_COMMAND}" -E make_directory "${DLL_FOLDER}"
    COMMAND "${CMAKE_COMMAND}" -E copy_if_different "$<TARGET_FILE:${PROJECT_NAME}>" "${DLL_FOLDER}/$<TARGET_FILE_NAME:${PROJECT_NAME}>"
    COMMAND "${CMAKE_COMMAND}" -E copy_directory "${CMAKE_CURRENT_SOURCE_DIR}/dist" "${OUTPUT_FOLDER}"
    VERBATIM)
