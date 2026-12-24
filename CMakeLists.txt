cmake_minimum_required(VERSION 3.20)
project(MIND VERSION 1.0.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_executable(mind_reference main.cpp)
if(MSVC)
    target_compile_options(mind_reference PRIVATE /W4 /WX /permissive-)
else()
    target_compile_options(mind_reference PRIVATE -Wall -Wextra -Wpedantic -Werror)
endif()

include(CTest)
if(BUILD_TESTING)
    add_test(NAME mind_cpp_reference_self_test COMMAND mind_reference --self-test)
endif()
