cmake_minimum_required(VERSION 3.30)
cmake_policy(SET CMP0168 NEW) # eliminate the sub-build

list(APPEND CMAKE_MODULE_PATH "${CMAKE_SOURCE_DIR}/cmake/module/")

include(CMakePrintHelpers)

if(NOT DEFINED SKBUILD_PROJECT_NAME)
    # to make CMake happy, if not running under skbuild
    if(DEFINED ENV{MCKIT_PROJECT_VERSION})
        set(MCKIT_PROJECT_VERSION $ENV{MCKIT_PROJECT_VERSION})
    else()
        execute_process(
            COMMAND uv version --short
            WORKING_DIRECTORY ${CMAKE_SOURCE_DIR}
            OUTPUT_VARIABLE MCKIT_PROJECT_VERSION
            RESULT_VARIABLE _execution_result
        )
        if(NOT ${_execution_result} STREQUAL "0")
            message(WARNING "mckit version is not found")
            set(MCKIT_PROJECT_VERSION "0.10.2")
        endif()
        string(STRIP ${MCKIT_PROJECT_VERSION} MCKIT_PROJECT_VERSION)
    endif()
    set(SKBUILD_PROJECT_NAME mckit)
    set(SKBUILD_PROJECT_VERSION ${MCKIT_PROJECT_VERSION})
endif()

cmake_print_variables(SKBUILD_PROJECT_VERSION SKBUILD_STATE)

# CMake's platform modules initialize CMAKE_BUILD_TYPE to a toolchain-specific
# default (Debug for MSVC single-config generators) during project(), even when
# the user did not request a build type. Remember whether one was requested
# explicitly so SetBuildType can tell it apart from that implicit default.
if(DEFINED CMAKE_BUILD_TYPE OR DEFINED ENV{CMAKE_BUILD_TYPE})
    set(MCKIT_BUILD_TYPE_EXPLICIT ON)
endif()

project(
    ${SKBUILD_PROJECT_NAME}
    VERSION ${SKBUILD_PROJECT_VERSION}
    DESCRIPTION "mckit geometry extension"
    LANGUAGES C CXX
)

if(SKBUILD)
    message(STATUS "The project is built using scikit-build")
endif()

# Only do these if this is the main project, and not if it is included through
# add_subdirectory
if(CMAKE_PROJECT_NAME STREQUAL PROJECT_NAME)
    include(SetBuildType)
    include(NoInSourceBuild)
    include(UpdateGitSubModules)

    # Libc++ has no support compiler extensions for modules.
    set(CMAKE_CXX_EXTENSIONS OFF)
    # Set C++ standard
    set(CMAKE_CXX_STANDARD 20)
    # Use Inter Procedural Optimization, if possible
    include(CheckIPOSupported)
    check_ipo_supported(RESULT ipo_supported)
    set(CMAKE_INTERPROCEDURAL_OPTIMIZATION ${ipo_supported})
    cmake_print_variables(ipo_supported)
endif()

option(MCKIT_BUILD_TEST "Build and run MCKIT CTEST suite" FALSE)
option(MCKIT_BUILD_COVERAGE "Check coverage of MCKIT CTEST suite" FALSE)
option(MCKIT_BUILD_MEMCHECK "Check memory leaks with valgrind" FALSE)
if(NOT MCKIT_BUILD_TEST)
    set(MCKIT_BUILD_COVERAGE FALSE)
    set(MCKIT_BUILD_MEMCHECK FALSE)
endif()

if(WIN32)
    set(Python_FIND_VIRTUALENV FIRST)
endif()

find_package(Python COMPONENTS Interpreter Development.Module NumPy)

add_subdirectory(extern)

add_library(
    geometry_objs
    STATIC
    src/mckit/_geometry/box.cpp
    src/mckit/_geometry/shape.cpp
    src/mckit/_geometry/surface.cpp
    src/mckit/_geometry/stats.cpp
    src/mckit/_geometry/transformation.cpp
    src/mckit/_geometry/stats.h
    src/mckit/_geometry/hash.h
    src/mckit/_geometry/rand.h
    src/mckit/_geometry/vecops.h
)
target_include_directories(
    geometry_objs
    PUBLIC
        ${CMAKE_CURRENT_SOURCE_DIR}/src/mckit/_geometry
        ${Python_NumPy_INCLUDE_DIRS}
)
set_target_properties(geometry_objs PROPERTIES POSITION_INDEPENDENT_CODE 1)
if(MCKIT_BUILD_COVERAGE AND CMAKE_BUILD_TYPE STREQUAL Debug)
    target_compile_options(geometry_objs PRIVATE --coverage)
    target_link_options(geometry_objs PUBLIC --coverage)
    add_custom_command(
        TARGET geometry_objs
        PRE_BUILD
        COMMAND find ${CMAKE_BINARY_DIR} -type f -name '*.gcda' -exec rm {} +
    )
endif()
target_link_libraries(geometry_objs PUBLIC nlopt)
include(Format)
format(geometry_objs src/mckit/_geometry)
# TODO @dvp: fix clang-tidy warnings allowing more checks in .clang-tidy config,
# when ctest testing coverage reaches at least 80% include(ClangTidy)
# AddClangTidy(geometry_objs)

# nanobind must be told explicitly that it targets a free-threaded interpreter,
# so that the extension declares itself safe to run without the GIL (PEP 703).
# 'NB_FREE_THREADED' is computed by nanobind from the interpreter ABI tag.
set(MCKIT_NANOBIND_OPTIONS "")
if(NB_FREE_THREADED)
    list(APPEND MCKIT_NANOBIND_OPTIONS FREE_THREADED)
endif()

nanobind_add_module(geometry ${MCKIT_NANOBIND_OPTIONS} src/mckit/_geometry/geometrymodule.cpp)
target_link_libraries(geometry PUBLIC geometry_objs)
if(NOT WIN32)
    target_link_libraries(geometry PUBLIC pthread m dl)
endif()

# fix rpath
# https://scikit-build-core.readthedocs.io/en/latest/guide/dynamic_link.html
if(APPLE)
    set(origin_token "@loader_path")
else()
    set(origin_token "$ORIGIN")
endif()
set_property(TARGET geometry PROPERTY INSTALL_RPATH "${origin_token}/../../..")
install(TARGETS geometry LIBRARY DESTINATION ${SKBUILD_PROJECT_NAME})

include(FetchContent)
# set(FETCHCONTENT_BASE_DIR "${CMAKE_SOURCE_DIR}/_deps")
include(fetchcontent-offline)
fetchcontent_disconnectedifoffline()

if(MCKIT_BUILD_TEST)
    add_subdirectory(ctests)
endif()

include(FeatureSummary)

if(CMAKE_PROJECT_NAME STREQUAL PROJECT_NAME)
    feature_summary(WHAT ENABLED_FEATURES DISABLED_FEATURES PACKAGES_FOUND)
    feature_summary(FILENAME ${CMAKE_CURRENT_BINARY_DIR}/features.log WHAT ALL)
endif()
