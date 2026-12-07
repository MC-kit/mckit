# Set CMAKE_BUILD_TYPE to Release by default for single-config generators.
#
# CMake's platform modules give single-config MSVC generators an implicit Debug
# default (CMAKE_BUILD_TYPE_INIT) when project() enables the languages. That
# value looks exactly like a user-requested Debug, so only trust it when a build
# type was actually requested: either it was set before project() (captured as
# MCKIT_BUILD_TYPE_EXPLICIT in CMakeLists.txt) or it came from the environment.
unset(chosen_build_type)

if(NOT CMAKE_CONFIGURATION_TYPES)
    set(default_build_type "Release")
    message(STATUS "CMAKE_BUILD_TYPE=${CMAKE_BUILD_TYPE}")

    if(NOT CMAKE_BUILD_TYPE)
        message(
            STATUS
            "Setting build type to '${default_build_type}' as none was specified."
        )
        set(chosen_build_type "${default_build_type}")
    elseif(
        CMAKE_BUILD_TYPE STREQUAL "Debug"
        AND NOT MCKIT_BUILD_TYPE_EXPLICIT
        AND NOT DEFINED ENV{CMAKE_BUILD_TYPE}
    )
        message(
            STATUS
            "CMake defaulted to 'Debug' without an explicit request; setting build type to '${default_build_type}'."
        )
        set(chosen_build_type "${default_build_type}")
    endif()

    if(DEFINED chosen_build_type)
        set(CMAKE_BUILD_TYPE
            "${chosen_build_type}"
            CACHE STRING
            "Choose the type of build."
            FORCE
        )
        # Set the possible values of build type for cmake-gui
        set_property(
            CACHE CMAKE_BUILD_TYPE
            PROPERTY STRINGS "Debug" "Release" "MinSizeRel" "RelWithDebInfo"
        )
    endif()
endif()
