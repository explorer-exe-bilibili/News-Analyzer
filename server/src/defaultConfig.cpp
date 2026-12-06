#include<config.h>

void core::Config::setDefaultConfig() {
    setifno("serverPort", ConfigItem("8080"));
}