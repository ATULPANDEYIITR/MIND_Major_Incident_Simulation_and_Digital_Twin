#include <cmath>
#include <iomanip>
#include <iostream>
#include <string>
#include <utility>
#include <vector>

namespace {
constexpr double clamp01(double value) {
    return value < 0.0 ? 0.0 : (value > 1.0 ? 1.0 : value);
}

double weighted_risk(const std::vector<std::pair<double, double>>& impacts) {
    double weighted_sum = 0.0;
    double total_weight = 0.0;
    for (const auto& [impact, weight] : impacts) {
        if (!std::isfinite(impact) || !std::isfinite(weight) || weight < 0.0) {
            return -1.0;
        }
        weighted_sum += clamp01(impact) * weight;
        total_weight += weight;
    }
    return total_weight > 0.0 ? weighted_sum / total_weight : 0.0;
}
}  // namespace

int main(int argc, char* argv[]) {
    const std::string command = argc > 1 ? argv[1] : "--help";
    if (command == "--version") {
        std::cout << "MIND C++ reference target 1.0.0\n";
        return 0;
    }
    if (command == "--self-test") {
        const double value = weighted_risk({{0.50, 0.70}, {0.25, 0.30}});
        if (std::abs(value - 0.425) > 1e-9 || weighted_risk({{0.5, -1.0}}) >= 0.0) {
            std::cerr << "MIND C++ reference self-test failed\n";
            return 1;
        }
        std::cout << "MIND C++ reference self-test passed\n";
        return 0;
    }
    if (command == "--help" || command == "-h") {
        std::cout << "MIND - Major Incident Simulation and Digital Twin\n"
                  << "Usage: mind_reference [--help|--version|--self-test]\n"
                  << "The interactive simulator is started with: python main.py serve\n";
        return 0;
    }
    std::cerr << "Unknown option: " << command << "\n";
    return 2;
}
