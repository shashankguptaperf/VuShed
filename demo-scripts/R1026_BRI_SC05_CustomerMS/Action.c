Action()
{
    lr_start_transaction("T01_GetCustomerDetails");
    lr_output_message("Customer inquiry transaction executed");
    lr_end_transaction("T01_GetCustomerDetails", LR_AUTO);
    return 0;
}
