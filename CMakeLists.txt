cmake_minimum_required(VERSION 3.20)

project(PFIN_Personal_Financial_Planning_and_Simulation_Platform
    VERSION 1.1.2
    DESCRIPTION "A transparent personal financial planning and simulation toolkit"
    LANGUAGES CXX
)

add_executable(pfin-cpp main.cpp)
target_compile_features(pfin-cpp PRIVATE cxx_std_17)

if(MSVC)
    target_compile_options(pfin-cpp PRIVATE /W4 /permissive-)
else()
    target_compile_options(pfin-cpp PRIVATE -Wall -Wextra -Wpedantic -Wconversion -Wshadow)
endif()

enable_testing()
add_test(
    NAME cpp_smoke
    COMMAND pfin-cpp --initial 1000 --monthly 100 --annual-return 0 --years 1 --inflation 0
)
add_test(
    NAME cpp_rejects_negative_contribution
    COMMAND pfin-cpp --initial 1000 --monthly -1 --annual-return 0.05 --years 1
)
set_tests_properties(cpp_rejects_negative_contribution PROPERTIES WILL_FAIL TRUE)
