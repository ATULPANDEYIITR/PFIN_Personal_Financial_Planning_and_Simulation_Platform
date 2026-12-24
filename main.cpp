#include <cmath>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>

namespace {

struct Inputs {
    double initial = 25000.0;
    double monthly = 500.0;
    double annual_return = 0.06;
    double inflation = 0.03;
    int years = 10;
};

void print_help() {
    std::cout
        << "PFIN deterministic savings projection (C++ reference calculator)\n\n"
        << "Usage: pfin-cpp [options]\n"
        << "  --initial AMOUNT          Starting invested balance (default: 25000)\n"
        << "  --monthly AMOUNT          End-of-month contribution (default: 500)\n"
        << "  --annual-return RATE      Annual effective return as a decimal (default: 0.06)\n"
        << "  --inflation RATE          Annual inflation as a decimal (default: 0.03)\n"
        << "  --years INTEGER           Projection horizon, 1-60 (default: 10)\n"
        << "  --help                    Show this help\n\n"
        << "This is an educational deterministic scenario, not a forecast or advice.\n";
}

double parse_number(const std::string& raw, const std::string& option) {
    char* end = nullptr;
    const double value = std::strtod(raw.c_str(), &end);
    if (raw.empty() || end == raw.c_str() || *end != '\0' || !std::isfinite(value)) {
        throw std::invalid_argument("Invalid numeric value for " + option + ": " + raw);
    }
    return value;
}

Inputs parse_args(int argc, char* argv[]) {
    Inputs inputs;
    for (int index = 1; index < argc; ++index) {
        const std::string option(argv[index]);
        if (option == "--help" || option == "-h") {
            print_help();
            std::exit(0);
        }
        if (index + 1 >= argc) {
            throw std::invalid_argument("Missing value for " + option);
        }
        const std::string value(argv[++index]);
        if (option == "--initial") {
            inputs.initial = parse_number(value, option);
        } else if (option == "--monthly") {
            inputs.monthly = parse_number(value, option);
        } else if (option == "--annual-return") {
            inputs.annual_return = parse_number(value, option);
        } else if (option == "--inflation") {
            inputs.inflation = parse_number(value, option);
        } else if (option == "--years") {
            const double parsed = parse_number(value, option);
            if (std::floor(parsed) != parsed || parsed < 1.0 || parsed > 60.0) {
                throw std::invalid_argument("--years must be an integer between 1 and 60");
            }
            inputs.years = static_cast<int>(parsed);
        } else {
            throw std::invalid_argument("Unknown option: " + option);
        }
    }

    constexpr double max_money = 1.0e15;
    if (inputs.initial < 0.0 || inputs.initial > max_money) {
        throw std::invalid_argument("--initial must be between 0 and 1e15");
    }
    if (inputs.monthly < 0.0 || inputs.monthly > max_money) {
        throw std::invalid_argument("--monthly must be between 0 and 1e15");
    }
    if (inputs.annual_return <= -0.95 || inputs.annual_return > 1.0) {
        throw std::invalid_argument("--annual-return must be greater than -0.95 and at most 1.0");
    }
    if (inputs.inflation < 0.0 || inputs.inflation > 0.5) {
        throw std::invalid_argument("--inflation must be between 0 and 0.5");
    }
    return inputs;
}

double project(const Inputs& inputs) {
    const double monthly_return = std::pow(1.0 + inputs.annual_return, 1.0 / 12.0) - 1.0;
    const int months = inputs.years * 12;
    double balance = inputs.initial;
    for (int month = 0; month < months; ++month) {
        balance = balance * (1.0 + monthly_return) + inputs.monthly;
        if (!std::isfinite(balance) || balance > std::numeric_limits<double>::max() / 2.0) {
            throw std::overflow_error("Projection exceeded the supported numeric range");
        }
    }
    return balance;
}

}  // namespace

int main(int argc, char* argv[]) {
    try {
        const Inputs inputs = parse_args(argc, argv);
        const double nominal = project(inputs);
        const double real = nominal / std::pow(1.0 + inputs.inflation, inputs.years);
        std::cout << std::fixed << std::setprecision(2)
                  << "PFIN deterministic projection\n"
                  << "Nominal ending balance: " << nominal << "\n"
                  << "Inflation-adjusted balance: " << real << "\n"
                  << "Total contributions: " << inputs.monthly * inputs.years * 12 << "\n"
                  << "Horizon: " << inputs.years << " years\n"
                  << "Assumption: constant annual effective return; contributions at month-end.\n"
                  << "Educational simulation only. Not financial advice.\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "Error: " << error.what() << "\nRun 'pfin-cpp --help' for usage.\n";
        return 2;
    }
}
